import streamlit as st
from PIL import Image

from app.utils import load_input, has_digital_text_layer, extract_chars_digital, extract_words_ocr
from app.metadata_analysis import analyze_metadata
from app.text_analysis import analyze_text_digital, analyze_text_ocr
from app.layout_analysis import analyze_layout_digital, analyze_layout_ocr
from app.image_forensics import error_level_analysis, copy_move_detection
from app.fusion import fuse, DEFAULT_WEIGHTS

st.set_page_config(page_title="Document Authenticity Analyzer", layout="wide")

st.title("📄 Document Authenticity Analysis — MVP")
st.caption(
    "Combines text, layout, image-forensic and metadata signals into one "
    "risk report. Research prototype — a HIGH score is a reason to verify "
    "further, not legal proof of forgery."
)

with st.sidebar:
    st.header("Fusion weights")
    st.caption("Adjust how much each signal contributes to the overall score.")
    w_text = st.slider("Text anomaly", 0.0, 1.0, DEFAULT_WEIGHTS["text"], 0.05)
    w_layout = st.slider("Layout anomaly", 0.0, 1.0, DEFAULT_WEIGHTS["layout"], 0.05)
    w_image = st.slider("Image forensics", 0.0, 1.0, DEFAULT_WEIGHTS["image"], 0.05)
    w_metadata = st.slider("Metadata anomaly", 0.0, 1.0, DEFAULT_WEIGHTS["metadata"], 0.05)
    weights = {"text": w_text, "layout": w_layout, "image": w_image, "metadata": w_metadata}

    st.divider()
    st.markdown(
        "**Limitations (read this):**\n"
        "- Detects *careless* tampering (mismatched fonts, misaligned fields, "
        "recompression artifacts), not a fully regenerated forgery.\n"
        "- Scanned/photographed documents carry far less signal than "
        "born-digital PDFs — confidence should be read accordingly.\n"
        "- Metadata is easy to strip/fake, so it's weighted lowest by default."
    )

uploaded = st.file_uploader("Upload a PDF or image (certificate, invoice, mark sheet...)",
                             type=["pdf", "png", "jpg", "jpeg"])

if uploaded:
    file_bytes = uploaded.read()
    doc = load_input(file_bytes, uploaded.name)
    page = doc["pil_pages"][0]  # MVP: analyze first page

    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("Uploaded document")
        st.image(page, width='stretch')

    with st.spinner("Running text / layout / image / metadata analysis..."):
        is_pdf = doc["kind"] == "pdf"
        digital = is_pdf and has_digital_text_layer(file_bytes)

        # --- Text + Layout ---
        if digital:
            pages_chars = extract_chars_digital(file_bytes)
            text_findings = analyze_text_digital(pages_chars)
            layout_findings = analyze_layout_digital(pages_chars)
            source_note = "digital PDF text layer (high reliability)"
            words = []
        else:
            try:
                words = extract_words_ocr(page)
                text_findings = analyze_text_ocr(words)
                layout_findings = analyze_layout_ocr(words)
                source_note = "OCR on rasterized page (lower reliability than a digital text layer)"
            except RuntimeError as e:
                st.error(f"⚠️ Text/layout analysis skipped: {e}")
                st.info(
                    "Continuing with image forensics and metadata only — "
                    "the overall score below reflects a partial analysis."
                )
                words = []
                text_findings = {"anomalies": [], "score": 0, "flagged_lines": [],
                                  "flagged_words": []}
                layout_findings = {"anomalies": [], "score": 0, "flagged_fields": []}
                source_note = "OCR unavailable — text/layout signals not included"

        # --- Image forensics ---
        ela_score, heatmap, hot_regions = error_level_analysis(page)
        cm_findings = copy_move_detection(page)
        image_score = min(100, int(0.7 * ela_score + 0.3 * cm_findings["score"]))
        image_anomalies = []
        if hot_regions:
            image_anomalies.append(
                f"Error Level Analysis found {len(hot_regions)} localized region(s) "
                "with different compression history than the rest of the page."
            )
        image_anomalies.extend(cm_findings["anomalies"])

        # --- Metadata ---
        meta_findings = analyze_metadata(file_bytes, is_pdf)

        scores = {
            "text": text_findings["score"],
            "layout": layout_findings["score"],
            "image": image_score,
            "metadata": meta_findings["score"],
        }
        report = fuse(scores, weights)

    with col2:
        st.subheader("Authenticity report")
        risk = report["risk_level"]
        color = {"HIGH": "🔴", "MEDIUM": "🟠", "LOW": "🟢"}[risk]
        st.markdown(f"### {color} Authenticity Risk: **{risk}**")
        st.metric("Overall anomaly score", f"{report['overall_score']} / 100")
        st.caption(f"Text/layout source: {source_note}")

        st.markdown("**Score breakdown**")
        for method, d in report["breakdown"].items():
            st.write(
                f"- **{method.capitalize()}**: raw {d['raw_score']}/100 "
                f"× weight {d['weight']:.2f} → contributes {d['contribution']}"
            )
            st.progress(min(int(d["raw_score"]), 100))

    st.divider()
    st.subheader("Suspicious areas")

    tabs = st.tabs(["Text", "Layout", "Image forensics (ELA heatmap)", "Metadata"])

    with tabs[0]:
        if text_findings["anomalies"]:
            for a in text_findings["anomalies"]:
                st.warning(a)
        else:
            st.success("No text-level anomalies detected.")

    with tabs[1]:
        if layout_findings["anomalies"]:
            for a in layout_findings["anomalies"]:
                st.warning(a)
        else:
            st.success("No layout/alignment anomalies detected.")

    with tabs[2]:
        st.image(heatmap, caption="Brighter = higher error level (possible edit/recompression)",
                  width='stretch')
        for a in image_anomalies:
            st.warning(a)
        if not image_anomalies:
            st.success("No localized compression or copy-move anomalies detected.")

    with tabs[3]:
        for k, v in meta_findings["facts"].items():
            st.write(f"**{k}:** {v}")
        if not meta_findings["applicable"]:
            st.info("Metadata analysis only applies to PDF files.")
        for a in meta_findings["anomalies"]:
            st.warning(a)

else:
    st.info("Upload a document to run the analysis.")
