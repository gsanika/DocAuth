"""
Method D — Metadata analysis.

Deliberately conservative: metadata is trivial to strip or forge, so this
module NEVER contributes more than a supporting signal. It surfaces facts
for a human to weigh, and only mildly nudges the fused score.
"""
import io
import pikepdf


def analyze_metadata(file_bytes: bytes, is_pdf: bool):
    result = {
        "applicable": is_pdf,
        "facts": {},
        "anomalies": [],
        "score": 0,  # 0-100 anomaly score, kept low-weight by design
    }
    if not is_pdf:
        result["facts"]["note"] = "No embedded metadata available for image files."
        return result

    try:
        pdf = pikepdf.open(io.BytesIO(file_bytes))
        info = pdf.docinfo
        creation = str(info.get("/CreationDate", "")) if info else ""
        modified = str(info.get("/ModDate", "")) if info else ""
        producer = str(info.get("/Producer", "")) if info else ""
        creator = str(info.get("/Creator", "")) if info else ""

        result["facts"] = {
            "CreationDate": creation or "(missing)",
            "ModDate": modified or "(missing)",
            "Producer": producer or "(missing)",
            "Creator": creator or "(missing)",
        }

        if not creation and not modified and not producer:
            result["anomalies"].append(
                "All standard metadata fields are missing — commonly happens when "
                "a document is stripped/re-saved to hide edit history."
            )
            result["score"] += 30

        if creation and modified and creation != modified:
            result["anomalies"].append(
                "Modification date differs from creation date — the file was "
                "opened and re-saved after it was first produced."
            )
            result["score"] += 25

        editor_signatures = ["photoshop", "gimp", "canva", "paint", "illustrator"]
        combined = (producer + " " + creator).lower()
        for sig in editor_signatures:
            if sig in combined:
                result["anomalies"].append(
                    f"Producer/Creator field mentions '{sig}', which is an image/"
                    "graphic editor, not a typical document-issuing system."
                )
                result["score"] += 35
                break

        result["score"] = min(result["score"], 100)
        pdf.close()
    except Exception as e:
        result["facts"]["error"] = f"Could not read metadata ({e})"

    return result
