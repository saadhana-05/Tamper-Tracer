# TamperTracer — Document Detector (MVP)

## Requirements
- Python 3.9+
- System: Tesseract OCR and Poppler installed (see README section above)

## Setup
1. Create a virtualenv:
python -m venv venv
source venv/bin/activate # Windows: venv\Scripts\activate
2. Install Python packages:
pip install -r requirements.txt

3. Ensure `tesseract` and `poppler` are installed and available in PATH.

4. Run the Flask app:
python app.py

5. Open http://127.0.0.1:5000 in your browser.

## How it works (MVP)
- Upload PDF or image
- If PDF, first page converted to image
- ELA performed (recompress + difference). Heatmap saved in `uploads/`
- OCR with Tesseract produces word confidences, simple spacing/height checks
- Simple rule-based combination yields "Genuine" or "Tampered / Suspicious" plus reasons.

## Notes & improvements
- ELA thresholds are heuristic; tune on real dataset.
- Add authenticated templates for official documents to perform template matching.
- Use ML classifier trained on real tampered vs genuine samples for better accuracy.
- Add multi-page PDF support, report generation (PDF), and server-side rate limiting.
