"""
Regenerates the two example PDFs in this folder:
  sample_genuine.pdf   - a clean synthetic certificate
  sample_tampered.pdf  - the same certificate with the CGPA field edited
                          in a different font/size, exactly the scenario
                          described in the original write-up

Run from the project root: python examples/generate_samples.py
Then upload either file to the Streamlit app to see the report.
"""
import pymupdf as fitz

def make_genuine(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "CERTIFICATE", fontsize=14, fontname="helv")
    page.insert_text((72, 130), "Student Name : Rahul Sharma", fontsize=12, fontname="helv")
    page.insert_text((72, 150), "Course       : B.Tech", fontsize=12, fontname="helv")
    page.insert_text((72, 170), "CGPA         : 8.4", fontsize=12, fontname="helv")
    page.insert_text((72, 190), "Year         : 2026", fontsize=12, fontname="helv")
    doc.save(path)
    doc.close()

def make_tampered(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "CERTIFICATE", fontsize=14, fontname="helv")
    page.insert_text((72, 130), "Student Name : Rahul Sharma", fontsize=12, fontname="helv")
    page.insert_text((72, 150), "Course       : B.Tech", fontsize=12, fontname="helv")
    page.insert_text((72, 170), "CGPA         :", fontsize=12, fontname="helv")
    page.insert_text((150, 171.5), " 9.4", fontsize=12.6, fontname="tiro")  # different font+size, slight offset
    page.insert_text((72, 190), "Year         : 2026", fontsize=12, fontname="helv")
    doc.save(path)
    doc.close()

if __name__ == "__main__":
    make_genuine("examples/sample_genuine.pdf")
    make_tampered("examples/sample_tampered.pdf")
    print("Generated examples/sample_genuine.pdf and examples/sample_tampered.pdf")
