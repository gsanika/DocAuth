# Document Authenticity Analysis — Streamlit MVP

A working prototype of the pipeline you sketched out: upload a PDF/image,
and get a fused authenticity risk report combining text, layout, image
forensics, and metadata signals — with a transparent, adjustable score
breakdown instead of a single unexplained "fake/real" verdict.

## Quick start (Windows — you run backends on :8000, so pick a different port)

```bash
cd docauth
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

You also need the **Tesseract OCR engine** installed system-wide (not just
the Python wrapper) for scanned/photographed documents to work:
- Windows: install from https://github.com/UB-Mannheim/tesseract/wiki,
  then either add it to PATH or set
  `pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"`
  at the top of `app/utils.py`.

Then run:
```bash
streamlit run streamlit_app.py --server.port 8501
```

## Deploying to Streamlit Community Cloud

Your error (`ModuleNotFoundError` on `import pytesseract`, or later
`TesseractNotFoundError`) happens because Streamlit Cloud only installs
**Python packages** from `requirements.txt` automatically — it does NOT
install system-level programs like the Tesseract binary itself unless you
tell it to. Two things must both be true:

1. **`requirements.txt` must be committed and pushed to your GitHub repo**,
   in the same folder as `streamlit_app.py`. If you only ran
   `pip install` locally and never committed the file, Cloud never sees it.
   Double check with `git status` / on GitHub's web UI that the file is
   actually there.
2. **`packages.txt` must also be committed**, in the same folder, containing
   exactly one line: `tesseract-ocr`. This file is already included in this
   project — it tells Streamlit Cloud to run `apt-get install tesseract-ocr`
   before starting your app. Without it, `pytesseract` (the Python wrapper)
   can install fine, but it has nothing to actually talk to.

After pushing both files, go to your app on share.streamlit.io → **Manage
app** → **Reboot app** (a plain git push sometimes redeploys automatically,
but a manual reboot guarantees the new packages.txt gets picked up).

If OCR still isn't available for some reason, the app now degrades
gracefully instead of crashing — it'll show a warning and continue with
image forensics + metadata only, rather than taking down the whole page.

## Project structure

```
docauth/
  streamlit_app.py         # UI + orchestration
  app/
    utils.py                # load PDF/image, extract text (digital layer or OCR)
    text_analysis.py        # Method A — font/size consistency, OCR confidence dips
    layout_analysis.py      # Method B — label:value field alignment consistency
    image_forensics.py      # Method C — Error Level Analysis + copy-move detection
    metadata_analysis.py    # Method D — PDF creation/mod dates, producer/creator
    fusion.py                # Method E — weighted score combination + risk level
```

## What actually works right now

- **Born-digital PDFs** (real text layer, e.g. exported from Word/LaTeX or a
  university's own PDF generator): text and layout analysis are reliable —
  they read exact font names/sizes and character coordinates from the PDF
  itself, no OCR error involved. This directly catches the scenario from
  your write-up (a field edited in a different font/size or nudged a point
  or two out of alignment).
- **Scanned/photographed documents**: falls back to Tesseract OCR. Text and
  layout signals are noisier here by nature (OCR error looks similar to
  tampering) — the UI tells you which mode was used so you can weigh
  confidence accordingly.
- **Metadata**: reads `/CreationDate`, `/ModDate`, `/Producer`, `/Creator`
  from the PDF. Deliberately low-weighted by default since it's trivial to
  strip or spoof — treated as supporting evidence, never as proof, per your
  own writeup.
- **Fusion**: weighted sum, weights visible and adjustable via sliders, full
  per-method breakdown shown — not a black box score.

## Known, honest limitations (worth stating in a report/viva)

1. **Image forensics (ELA) needs real photographic texture to work.**
   Error Level Analysis relies on JPEG recompression artifacts. A clean,
   vector-rendered PDF page (no prior JPEG history) or a flat, noise-free
   synthetic image won't produce a meaningful ELA signature either way —
   this isn't a bug, it's how the technique works. It's genuinely useful
   mainly for scanned/photographed documents with real camera/scanner
   noise. This was verified directly while building this MVP: a synthetic
   double-compressed patch on a texture-free test image produced ~0 error
   at every quality level tested, while a genuine photo/scan with real
   noise would show a measurable difference. Say this explicitly if this
   comes up in review — it's a real, documented limitation of ELA in the
   literature, not a shortcut taken here.
2. **Layout analysis needs a real templated document.** It compares field
   alignment against the *other fields on the same page*, so it needs at
   least 3+ "Label : Value" rows with a consistent template to have a
   baseline to compare against. A one-off document, or a document where
   label lengths vary a lot with no fixed-width column, gives it less to
   work with.
3. **This detects careless tampering, not a fully regenerated forgery.**
   Someone who retypes the *entire* document in the original font, on the
   original template, and never introduces a font/spacing/compression
   mismatch will not be caught by this pipeline. That's true of nearly all
   passive forensic methods, not unique to this MVP — say so upfront.
4. **Copy-move detection is a lightweight ORB-based heuristic**, not the
   block-matching/PatchMatch-style algorithms used in production tools. It
   will miss subtle or heavily-blended duplicated regions.
5. **No trained ML fusion model yet.** The current fusion step is a
   documented weighted sum, not a classifier — by design, since a trained
   model needs a labeled tampered-document dataset this MVP doesn't have
   (see the "next steps" below).

## Natural next steps for the research side

- Build a synthetic tampered-document dataset (script that takes clean
  templates and applies controlled tamper types — font swap, field
  shift, recompression, copy-paste) with ground-truth labels, so you can
  report precision/recall per method and per tamper type instead of
  anecdotal demos.
- Replace the weighted-sum fusion with a small logistic regression /
  gradient-boosted model trained on that dataset once it exists.
- Add multi-quality ELA (sweep several JPEG qualities and look at the
  *shape* of the error curve per region, not just one quality) — this is
  what production tools do, and it's a meaningful upgrade over the
  single-quality version here.
