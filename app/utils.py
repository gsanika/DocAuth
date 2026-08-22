"""
Shared helpers: load an uploaded PDF/image, render pages to images,
and pull text either from the PDF's real text layer (born-digital PDFs)
or via OCR (scans / photos / flattened PDFs).
"""

import pytesseract
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
import io
import pymupdf as fitz  # PyMuPDF
import pdfplumber
import pytesseract
from PIL import Image


def is_pdf(filename: str) -> bool:
    return filename.lower().endswith(".pdf")


def load_input(file_bytes: bytes, filename: str):
    """
    Returns a dict describing the document:
      kind: 'pdf' or 'image'
      pil_pages: list of PIL images, one per page (len 1 for images)
      raw_bytes: original bytes (needed for metadata / ELA on PDFs we rasterize)
    """
    if is_pdf(filename):
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pil_pages = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            pil_pages.append(img)
        doc.close()
        return {"kind": "pdf", "pil_pages": pil_pages, "raw_bytes": file_bytes}
    else:
        img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        return {"kind": "image", "pil_pages": [img], "raw_bytes": file_bytes}


def has_digital_text_layer(file_bytes: bytes) -> bool:
    """A PDF has a usable text layer if pdfplumber can pull real characters
    (as opposed to a scanned image with no embedded text)."""
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                if page.chars:
                    return True
        return False
    except Exception:
        return False


def extract_chars_digital(file_bytes: bytes):
    """Return list of pages, each a list of char dicts with position/font/size,
    taken directly from the PDF's text layer (exact, no OCR error)."""
    pages_chars = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            pages_chars.append(page.chars)
    return pages_chars


def cluster_by_top(items, top_key, tolerance=3.5):
    """Group items (chars or words) into text lines by proximity of their
    'top' coordinate rather than exact rounding, so a value shifted by a
    point or two (typical of real tampering) still lands in the same row
    as its label instead of becoming an orphaned phantom line."""
    items_sorted = sorted(items, key=lambda i: i[top_key])
    lines = []
    current = []
    current_top = None
    for item in items_sorted:
        t = item[top_key]
        if current_top is None or abs(t - current_top) <= tolerance:
            current.append(item)
            current_top = t if current_top is None else (current_top + t) / 2
        else:
            lines.append(current)
            current = [item]
            current_top = t
    if current:
        lines.append(current)
    return lines


def extract_words_ocr(pil_image: Image.Image):
    """Return word-level OCR data (text, bbox, confidence) for a scanned/
    photographed page using Tesseract."""
    data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)
    words = []
    n = len(data["text"])
    for i in range(n):
        text = data["text"][i].strip()
        if not text:
            continue
        words.append({
            "text": text,
            "left": data["left"][i],
            "top": data["top"][i],
            "width": data["width"][i],
            "height": data["height"][i],
            "conf": float(data["conf"][i]) if data["conf"][i] != "-1" else -1.0,
            "line_num": data["line_num"][i],
            "block_num": data["block_num"][i],
        })
    return words
