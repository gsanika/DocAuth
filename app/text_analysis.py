"""
Method A — Text analysis.

Digital PDFs: group characters into lines, then flag lines where font
name/size is NOT uniform (a classic tell — someone edited one field and
their PDF editor substituted a fallback font, or the size drifted by a
fraction of a point trying to preserve line length).

Scanned/photo documents: no font metadata exists, so instead flag words
where OCR confidence drops sharply relative to the page's baseline —
a re-rendered, pasted-in, or blurred patch often reads worse to OCR
than genuinely printed text around it.
"""
from collections import Counter
import statistics
from .utils import cluster_by_top


def analyze_text_digital(pages_chars):
    findings = {"anomalies": [], "score": 0, "flagged_lines": []}
    total_lines = 0

    for page_chars in pages_chars:
        if not page_chars:
            continue
        # group chars into lines by proximity of 'top' position (tolerant
        # to the small vertical drift tampering typically introduces)
        lines = cluster_by_top(page_chars, "top")

        for chars in lines:
            total_lines += 1
            fonts = Counter(c["fontname"] for c in chars)
            sizes = [round(c["size"], 1) for c in chars]
            size_spread = max(sizes) - min(sizes) if sizes else 0
            text = "".join(c["text"] for c in sorted(chars, key=lambda c: c["x0"]))

            line_flagged = False
            reasons = []
            if len(fonts) > 1:
                # mixed fonts on one line of body text is unusual
                major_font, major_count = fonts.most_common(1)[0]
                minority = sum(fonts.values()) - major_count
                if minority >= 1 and len(text.strip()) > 2:
                    line_flagged = True
                    reasons.append(f"mixed fonts on one line ({dict(fonts)})")

            if size_spread > 0.6 and len(text.strip()) > 2:
                line_flagged = True
                reasons.append(f"font size varies within the line (Δ{size_spread:.1f}pt)")

            if line_flagged:
                x0 = min(c["x0"] for c in chars)
                x1 = max(c["x1"] for c in chars)
                top = min(c["top"] for c in chars)
                bottom = max(c["bottom"] for c in chars)
                findings["flagged_lines"].append({
                    "text": text.strip(), "reasons": reasons,
                    "bbox": (x0, top, x1, bottom),
                })

    if total_lines > 0:
        ratio = len(findings["flagged_lines"]) / total_lines
        findings["score"] = min(100, int(ratio * 400))  # a few flagged lines already matters
        for fl in findings["flagged_lines"]:
            findings["anomalies"].append(
                f"Line \"{fl['text'][:40]}\": " + "; ".join(fl["reasons"])
            )

    return findings


def analyze_text_ocr(words):
    """
    Real scanned documents (seals, watermarks, faded stamps, colored
    backgrounds) naturally contain regions that OCR poorly for entirely
    innocent reasons — comparing every word against the WHOLE page's
    average confidence produces a flood of false positives on exactly
    that kind of document, because the page-wide mean/stdev gets skewed
    by the presence of two different populations (clean printed text vs.
    background noise) rather than describing either one well.

    Fix: baseline each word against its own local block/line neighbors
    (Tesseract groups a watermark/seal into different blocks than a
    printed table), use robust median-based statistics instead of mean/
    stdev, and require an absolute confidence floor before flagging —
    genuinely near-zero-confidence text is almost always background
    noise, not a tampered field (a forger wants their edit to look
    convincing, not illegible).
    """
    findings = {"anomalies": [], "score": 0, "flagged_words": []}
    confs = [w["conf"] for w in words if w["conf"] >= 0]
    if len(confs) < 5:
        return findings

    # group by block so a watermark/seal region is judged against itself,
    # not against a clean printed table elsewhere on the page
    by_block = {}
    for w in words:
        if w["conf"] >= 0:
            by_block.setdefault(w["block_num"], []).append(w)

    for block_words in by_block.values():
        block_confs = [w["conf"] for w in block_words]
        if len(block_confs) < 4:
            continue  # too few words in this block for a stable baseline
        med = statistics.median(block_confs)
        mad = statistics.median([abs(c - med) for c in block_confs]) or 5.0
        # robust z-score equivalent; ~3.5 is a standard outlier cutoff for MAD
        threshold = med - 3.5 * mad * 1.4826

        for w in block_words:
            # require BOTH a strong local outlier AND a reasonable absolute
            # confidence (so near-zero background/watermark misreads,
            # which are almost never tampering, don't get flagged) AND a
            # real word (length > 2) to cut single-character noise
            if (w["conf"] < threshold and 30 <= w["conf"] < med - 15
                    and len(w["text"]) > 2):
                findings["flagged_words"].append({**w, "local_median": med})

    if words:
        ratio = len(findings["flagged_words"]) / len(words)
        findings["score"] = min(100, int(ratio * 700))
        # cap displayed anomalies; a long flood is itself a sign the
        # document/scan quality is poor rather than that every flagged
        # word is individually meaningful
        shown = findings["flagged_words"][:8]
        for w in shown:
            findings["anomalies"].append(
                f"Word \"{w['text']}\" has unusually low OCR confidence "
                f"({w['conf']:.0f} vs its local region's typical "
                f"{w['local_median']:.0f}) — may be a re-rendered or pasted patch."
            )
        extra = len(findings["flagged_words"]) - len(shown)
        if extra > 0:
            findings["anomalies"].append(
                f"...and {extra} more low-confidence word(s). A long list like "
                "this often means poor overall scan quality rather than many "
                "individually tampered fields — check the image forensics tab too."
            )

    return findings
