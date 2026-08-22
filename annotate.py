"""
Draws every flagged region directly on top of the document page, so the
report shows exactly WHERE each method's concern is instead of leaving
the person to cross-reference text descriptions against the image by eye.

Color legend:
  Text (font/OCR)  -> blue
  Layout            -> orange
  Image forensics   -> red
"""
from PIL import Image, ImageDraw, ImageFont

COLORS = {
    "text": (37, 99, 235),      # blue
    "layout": (234, 88, 12),    # orange
    "image": (220, 38, 38),     # red
}

LABELS = {"text": "TEXT", "layout": "LAYOUT", "image": "IMAGE"}


def _load_font(size=13):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except Exception:
        return ImageFont.load_default()


def build_annotated_image(base_image: Image.Image, boxes_by_method: dict, scale: float = 1.0):
    """
    boxes_by_method: {"text": [(x0,y0,x1,y1), ...], "layout": [...], "image": [...]}
    scale: multiply incoming coordinates by this (needed when boxes came
           from a PDF's point-coordinate text layer but the base_image is
           a rasterized bitmap at a different DPI).
    Returns a new PIL image with all boxes drawn, plus a small legend.
    """
    img = base_image.convert("RGB").copy()
    draw = ImageDraw.Draw(img, "RGBA")
    font = _load_font(max(12, int(img.width / 90)))
    pad = max(2, int(img.width / 500))

    any_boxes = False
    for method, boxes in boxes_by_method.items():
        color = COLORS.get(method, (100, 100, 100))
        for box in boxes:
            if not box or None in box:
                continue
            any_boxes = True
            x0, y0, x1, y1 = [c * scale for c in box]
            x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
            draw.rectangle([x0, y0, x1, y1], outline=color + (255,), width=3)
            draw.rectangle([x0, y0, x1, y1], fill=color + (35,))

    # legend, top-left corner, only if something was actually flagged
    if any_boxes:
        legend_items = [(LABELS[m], COLORS[m]) for m in ("text", "layout", "image")
                         if boxes_by_method.get(m)]
        lx, ly = 12, 12
        box_w = max(120, int(img.width * 0.16))
        line_h = font.size + 10
        panel_h = line_h * len(legend_items) + 12
        draw.rectangle([lx - 6, ly - 6, lx + box_w, ly + panel_h],
                        fill=(255, 255, 255, 220), outline=(60, 60, 60, 255))
        for i, (label, color) in enumerate(legend_items):
            y = ly + i * line_h
            draw.rectangle([lx, y, lx + 18, y + 18], fill=color + (255,))
            draw.text((lx + 26, y), label, fill=(20, 20, 20, 255), font=font)

    return img
