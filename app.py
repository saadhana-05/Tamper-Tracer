# app.py

import os
import uuid
from datetime import datetime
from flask import Flask, request, render_template, jsonify, send_file
from werkzeug.utils import secure_filename
from pdf2image import convert_from_path
from PIL import Image
import pytesseract

# ---- POPPLER PATH (must be extracted folder!) ----
poppler_path = r"C:\Users\SADHANA\Downloads\Release-25.11.0-0\poppler-25.11.0\Library\bin"

# ---- TESSERACT PATH ----
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

from utils import ensure_folders, run_ela, run_ocr_analysis, compute_verdict

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------
UPLOAD_FOLDER = "uploads"
REPORT_FOLDER = "reports"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["REPORT_FOLDER"] = REPORT_FOLDER

ensure_folders([UPLOAD_FOLDER, REPORT_FOLDER])


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/verify", methods=["POST"])
def verify():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "File type not allowed"}), 400

    filename = secure_filename(file.filename)
    unique_id = str(uuid.uuid4())[:8]
    base_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{unique_id}_{filename}"

    saved_path = os.path.join(app.config["UPLOAD_FOLDER"], base_name)
    file.save(saved_path)

    ext = filename.rsplit(".", 1)[1].lower()
    img_paths = []

    try:
        if ext == "pdf":
            # PDF → Image conversion
            pages = convert_from_path(
                saved_path,
                dpi=300,
                first_page=1,
                last_page=1,
                poppler_path=poppler_path
            )

            if len(pages) == 0:
                raise Exception("PDF has no pages")

            page_img = pages[0].convert("RGB")
            img_out = saved_path + "_page1.jpg"
            page_img.save(img_out, "JPEG", quality=95)
            img_paths.append(img_out)

        else:
            img_paths.append(saved_path)

    except Exception as e:
        return jsonify({"error": f"PDF conversion failed: {e}"}), 500

    results = []

    for img_p in img_paths:
        ela_result = run_ela(img_p)
        ocr_result = run_ocr_analysis(img_p)

        authenticity_score, verdict, reasons = compute_verdict(ela_result, ocr_result)

        results.append({
            "image": os.path.basename(img_p),
            "ela_score": ela_result["ela_score"],
            "ela_heatmap": os.path.basename(ela_result["ela_heatmap_path"]),
            "ocr_confidence": ocr_result["avg_confidence"],
            "ocr_warnings": ocr_result["warnings"],
            "verdict": verdict,
            "authenticity_score": round(authenticity_score, 3),
            "reasons": reasons
        })

    return jsonify({
        "file": os.path.basename(saved_path),
        "results": results
    })


@app.route("/uploads/<path:fname>")
def uploaded_file(fname):
    p = os.path.join(app.config["UPLOAD_FOLDER"], fname)
    if os.path.exists(p):
        return send_file(p)
    return "Not found", 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
