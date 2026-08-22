"""
Method C — Image forensics.

Error Level Analysis (ELA): re-save the image at a fixed JPEG quality and
diff it against the original. Regions that were edited/pasted-in more
recently than the rest of the image were compressed a different number of
times, so they light up differently under ELA than genuinely original
regions. It's a classic, well-documented technique — not proof by itself,
but a strong supporting signal, especially combined with layout/text hits
in the same area.

Copy-move detection: a lightweight ORB-keypoint-matching check for
duplicated regions within the same page (a common trick: copy a clean
digit/letter from elsewhere on the document and paste it over the target).
"""
import io
import numpy as np
import cv2
from PIL import Image, ImageChops


def error_level_analysis(pil_image: Image.Image, quality: int = 90):
    """Returns (ela_score 0-100, heatmap PIL image, hot_regions list of bboxes)."""
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, "JPEG", quality=quality)
    buf.seek(0)
    resaved = Image.open(buf)

    diff = ImageChops.difference(pil_image.convert("RGB"), resaved)
    diff_np = np.array(diff).astype(np.float32)
    gray_diff = diff_np.mean(axis=2)

    # normalize for visualization
    max_val = gray_diff.max() or 1.0
    heat = (gray_diff / max_val * 255).astype(np.uint8)
    heat_color = cv2.applyColorMap(heat, cv2.COLORMAP_JET)
    heatmap_img = Image.fromarray(cv2.cvtColor(heat_color, cv2.COLOR_BGR2RGB))

    # Baseline: on any text-heavy page, character edges create a lot of
    # small, LOW-to-MODERATE error everywhere — that's expected and not
    # suspicious. What actually signals tampering is a region whose error
    # is a genuine outlier relative to that baseline, not just "any" edge.
    background_level = float(np.percentile(gray_diff, 90))
    spike_threshold = max(background_level * 2.2, background_level + 15)

    _, thresh = cv2.threshold(heat, min(255, int(spike_threshold / (max_val + 1e-6) * 255)),
                               255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    hot_regions = []
    img_area = pil_image.width * pil_image.height
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w * h < 60:  # ignore single-character-edge noise specks
            continue
        if w * h > img_area * 0.3:  # ignore huge blobs (not localized tampering)
            continue
        region_mean = float(gray_diff[y:y + h, x:x + w].mean())
        hot_regions.append((x, y, w, h, region_mean))

    # score scales with how far above baseline the worst spikes are, and
    # how many distinct localized spikes exist — not raw edge count
    if hot_regions:
        worst_ratio = max(r[4] for r in hot_regions) / (background_level + 1e-6)
        score = min(100, int((worst_ratio - 1.0) * 25 + len(hot_regions) * 4))
    else:
        score = 0

    hot_regions_out = [(x, y, w, h) for (x, y, w, h, _) in hot_regions]
    return max(0, score), heatmap_img, hot_regions_out


def copy_move_detection(pil_image: Image.Image):
    """Lightweight duplicated-region check via ORB descriptor matching."""
    img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    orb = cv2.ORB_create(nfeatures=1500)
    kp, des = orb.detectAndCompute(img, None)

    findings = {"score": 0, "matches": 0, "anomalies": []}
    if des is None or len(kp) < 20:
        return findings

    bf = cv2.BFMatcher(cv2.NORM_HAMMING)
    matches = bf.knnMatch(des, des, k=3)  # k=3 because best match is always itself

    suspicious_pairs = 0
    for m in matches:
        if len(m) < 3:
            continue
        # m[0] is self-match (distance 0); compare the next best real match
        best_other = m[1]
        pt1 = kp[best_other.queryIdx].pt
        pt2 = kp[best_other.trainIdx].pt
        dist_px = ((pt1[0] - pt2[0]) ** 2 + (pt1[1] - pt2[1]) ** 2) ** 0.5
        # a strong, non-trivial-distance match = possible duplicated patch
        if best_other.distance < 32 and dist_px > 25:
            suspicious_pairs += 1

    findings["matches"] = suspicious_pairs
    findings["score"] = min(100, suspicious_pairs * 2)
    if suspicious_pairs > 15:
        findings["anomalies"].append(
            f"Found {suspicious_pairs} strongly-matching keypoint pairs at "
            "different locations — possible copy-pasted region within the document."
        )
    return findings
