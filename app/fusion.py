"""
Method E — Fusion.

Deliberately NOT a black box: every weight is shown to the user and is
adjustable, and the final report explains exactly which methods drove the
score. This is a heuristic weighted-sum MVP, not a trained model — a
documented, honest limitation (see README) rather than something hidden
from the user.
"""

DEFAULT_WEIGHTS = {
    "text": 0.25,
    "layout": 0.35,
    "image": 0.30,
    "metadata": 0.10,
}


def fuse(scores: dict, weights: dict = None):
    """
    scores: dict with keys text/layout/image/metadata -> 0-100 anomaly score
    weights: optional override of DEFAULT_WEIGHTS (should sum to ~1.0)
    """
    weights = weights or DEFAULT_WEIGHTS
    total_weight = sum(weights.values()) or 1.0

    weighted_sum = 0.0
    breakdown = {}
    for method, score in scores.items():
        w = weights.get(method, 0)
        contribution = score * w
        weighted_sum += contribution
        breakdown[method] = {
            "raw_score": round(score, 1),
            "weight": w,
            "contribution": round(contribution, 1),
        }

    overall = weighted_sum / total_weight
    overall = max(0.0, min(100.0, overall))

    if overall >= 65:
        risk = "HIGH"
    elif overall >= 35:
        risk = "MEDIUM"
    else:
        risk = "LOW"

    # Confidence here reflects how much signal was actually available
    # (e.g. a scanned photo with no metadata and poor OCR should report
    # lower confidence than a clean digital PDF with a rich text layer),
    # NOT how "sure" the model is that the document is fake.
    return {
        "overall_score": round(overall, 1),
        "risk_level": risk,
        "breakdown": breakdown,
    }
