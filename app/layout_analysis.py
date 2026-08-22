"""
Method B — Layout analysis.

Certificates, mark sheets, invoices etc. are almost always laid out as
repeated "Label : Value" rows produced by one template. That means the
colon position, the value's starting x-coordinate, and the gap between
label and value should be near-identical across rows. A tampered row
(re-typed and pasted back in) very often drifts by a few pixels/points
even when it "looks fine" to the eye.
"""
import re
import statistics
from .utils import cluster_by_top

LABEL_VALUE_RE = re.compile(r"^(.{2,30}?)\s*[:：]\s*(.+)$")


def _group_lines_from_chars(page_chars):
    lines = cluster_by_top(page_chars, "top")
    rows = []
    for chars in lines:
        chars = sorted(chars, key=lambda c: c["x0"])
        top = chars[0]["top"]
        bottom = max(c["bottom"] for c in chars)
        x0 = chars[0]["x0"]
        x1 = max(c["x1"] for c in chars)
        text = "".join(c["text"] for c in chars)
        colon_char = next((c for c in chars if c["text"] in ":："), None)
        value_start_x = None
        if colon_char is not None:
            after_colon = [c for c in chars if c["x0"] > colon_char["x0"] and c["text"].strip()]
            if after_colon:
                value_start_x = min(c["x0"] for c in after_colon)
        rows.append({
            "top": top,
            "text": text,
            "chars": chars,
            "colon_x": colon_char["x0"] if colon_char else None,
            "line_start_x": chars[0]["x0"] if chars else None,
            "value_start_x": value_start_x,
            "bbox": (x0, top, x1, bottom),
        })
    return rows


def _group_lines_from_words(words):
    lines = {}
    for w in words:
        lines.setdefault(w["line_num"], []).append(w)
    rows = []
    for line_num, ws in sorted(lines.items()):
        ws = sorted(ws, key=lambda w: w["left"])
        text = " ".join(w["text"] for w in ws)
        colon_word = next((w for w in ws if ":" in w["text"] or "：" in w["text"]), None)
        value_start_x = None
        if colon_word is not None:
            after_colon = [w for w in ws if w["left"] > colon_word["left"] and w is not colon_word]
            if after_colon:
                value_start_x = min(w["left"] for w in after_colon)
        x0 = ws[0]["left"] if ws else None
        top = ws[0]["top"] if ws else None
        x1 = max(w["left"] + w["width"] for w in ws) if ws else None
        bottom = max(w["top"] + w["height"] for w in ws) if ws else None
        rows.append({
            "top": top,
            "text": text,
            "colon_x": colon_word["left"] if colon_word else None,
            "line_start_x": x0,
            "value_start_x": value_start_x,
            "bbox": (x0, top, x1, bottom) if ws else None,
        })
    return rows


def _analyze_rows(rows):
    findings = {"anomalies": [], "score": 0, "flagged_fields": []}

    field_rows = [r for r in rows if LABEL_VALUE_RE.match(r["text"].strip())]
    if len(field_rows) < 3:
        return findings  # not enough structure to compare

    starts = [r["line_start_x"] for r in field_rows if r["line_start_x"] is not None]
    colons = [r["colon_x"] for r in field_rows if r["colon_x"] is not None]

    flagged_bboxes_seen = set()

    def flag_outliers(values, rows_subset, label):
        if len(values) < 3:
            return
        med = statistics.median(values)
        spread = statistics.pstdev(values) or 1.0
        for r, v in zip(rows_subset, values):
            if abs(v - med) > max(2.5 * spread, 4):  # points/pixels tolerance
                key = r["text"].strip()
                if key not in flagged_bboxes_seen:
                    flagged_bboxes_seen.add(key)
                    findings["flagged_fields"].append({"text": key, "bbox": r.get("bbox")})
                findings["anomalies"].append(
                    f"Row \"{r['text'].strip()[:40]}\" has {label} offset by "
                    f"{abs(v - med):.1f}pt from the template's usual position — "
                    "inconsistent alignment."
                )

    values = [r["value_start_x"] for r in field_rows if r.get("value_start_x") is not None]

    flag_outliers(starts, [r for r in field_rows if r["line_start_x"] is not None],
                  "left margin")
    flag_outliers(colons, [r for r in field_rows if r["colon_x"] is not None],
                  "label/value separator")
    flag_outliers(values, [r for r in field_rows if r.get("value_start_x") is not None],
                  "value start position")

    findings["score"] = min(100, len(findings["flagged_fields"]) * 35)
    return findings


def analyze_layout_digital(pages_chars):
    all_findings = {"anomalies": [], "score": 0, "flagged_fields": []}
    for page_chars in pages_chars:
        if not page_chars:
            continue
        rows = _group_lines_from_chars(page_chars)
        f = _analyze_rows(rows)
        all_findings["anomalies"].extend(f["anomalies"])
        all_findings["flagged_fields"].extend(f["flagged_fields"])
        all_findings["score"] = max(all_findings["score"], f["score"])
    return all_findings


def analyze_layout_ocr(words):
    rows = _group_lines_from_words(words)
    return _analyze_rows(rows)
