import os
from PIL import Image, ImageChops, ImageEnhance, ImageFilter
import numpy as np
import cv2
import pytesseract


def ensure_folders(list_of_folders):
    for f in list_of_folders:
        os.makedirs(f, exist_ok=True)


def run_ela(image_path, save_folder="uploads", quality=90):
    """
    Performs Error Level Analysis:
    - Re-saves the image at quality
    - Computes per-pixel difference
    - Produces normalized heatmap and a single ela_score (average diff)
    Returns dict with ela_score and path to heatmap image.
    """
    img = Image.open(image_path).convert("RGB")

    # Save recompressed image to buffer
    recompressed_path = os.path.join(save_folder, os.path.basename(image_path) + ".recompressed.jpg")
    img.save(recompressed_path, "JPEG", quality=quality)

    recompressed = Image.open(recompressed_path).convert("RGB")
    diff = ImageChops.difference(img, recompressed)

    # Amplify differences to make them visible
    enhancer = ImageEnhance.Brightness(diff)
    diff = enhancer.enhance(4.0)

    # Convert to grayscale and create heatmap-like image
    diff_gray = diff.convert("L")
    npdiff = np.array(diff_gray).astype("float32")

    # Normalize to 0-255
    if npdiff.max() != 0:
        npdiff = (npdiff / npdiff.max()) * 255.0
    else:
        npdiff = npdiff

    # Smooth a bit
    npdiff = cv2.GaussianBlur(npdiff, (5, 5), 0)

    # Create colored heatmap: map to BGR using cv2.applyColorMap
    heat = np.uint8(npdiff)
    heatmap = cv2.applyColorMap(heat, cv2.COLORMAP_TURBO)  # returns BGR

    # Overlay heatmap on original
    orig_np = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    overlay = cv2.addWeighted(orig_np, 0.6, heatmap, 0.4, 0)

    heatmap_path = os.path.join(save_folder, os.path.basename(image_path) + ".ela_heatmap.jpg")
    cv2.imwrite(heatmap_path, overlay)

    # Ela score: mean of diff intensities
    ela_score = float(np.mean(npdiff))

    return {
        "ela_score": ela_score,
        "ela_heatmap_path": heatmap_path,
        "raw_diff_max": float(np.max(npdiff))
    }


def run_ocr_analysis(image_path):
    """
    Runs pytesseract OCR and returns average confidence,
    and some simple spacing checks.
    """
    img = Image.open(image_path).convert("RGB")

    # Optionally resize to improve OCR
    width, height = img.size
    scale = 1
    if width < 1000:
        scale = 2
    img = img.resize((width * scale, height * scale), Image.BILINEAR)

    # Use pytesseract to get data
    custom_oem_psm_config = r'--oem 3 --psm 3'
    data = pytesseract.image_to_data(
        img, output_type=pytesseract.Output.DICT,
        config=custom_oem_psm_config, lang='eng'
    )

    confidences = []
    words = []
    warnings = []

    n_boxes = len(data['level'])
    for i in range(n_boxes):
        conf = data['conf'][i]
        text = data['text'][i].strip()

        if text != "":
            try:
                c = int(conf)
            except:
                try:
                    c = float(conf)
                except:
                    c = -1

            confidences.append(c)
            words.append(text)

    if len(confidences) == 0:
        avg_conf = 0.0
    else:
        avg_conf = float(
            sum([c for c in confidences if c >= 0]) /
            max(1, len([c for c in confidences if c >= 0]))
        )

    # ----- Spacing irregularity heuristics -----
    word_lengths = [len(w) for w in words if w]
    if len(word_lengths) > 0:
        avg_word_len = sum(word_lengths) / len(word_lengths)

        if avg_word_len > 10 and avg_conf < 80:
            warnings.append("Very long words with low OCR confidence — possible pasted/overlay text.")

        if avg_word_len < 2 and avg_conf < 70:
            warnings.append("Many very short OCR tokens with low confidence — possible noise or stamp overlays.")

    # Check mixed text heights
    heights = []
    for h in data['height']:
        try:
            heights.append(int(h))
        except:
            pass

    if len(heights) >= 3:
        median_h = sorted(heights)[len(heights) // 2]
        if (max(heights) - min(heights)) / (median_h + 1) > 2.5:
            warnings.append("Mixed text heights detected — text may be pasted from different sources.")

    return {
        "avg_confidence": round(avg_conf, 2),
        "num_words": len(words),
        "warnings": warnings,
        "raw_data": data
    }


def compute_verdict(ela_result, ocr_result, ela_threshold=10.0, ocr_threshold=75.0):
    """
    Simple rule-based combination:
    - if ela_score > ela_threshold or ocr_confidence < ocr_threshold -> tampered
    - authenticity score normalized to [0,100]
    """
    ela_score = ela_result["ela_score"]
    ocr_conf = ocr_result["avg_confidence"]

    # Normalize ela_score (empirical)
    ela_norm = max(0.0, min(100.0, (ela_score / 50.0) * 100.0))  # heuristic scaling
    ocr_norm = max(0.0, min(100.0, ocr_conf))

    # authenticity: higher is better
    authenticity = (100.0 - ela_norm) * 0.5 + ocr_norm * 0.5

    reasons = []
    verdict = "Genuine"

    if ela_score > ela_threshold:
        reasons.append(f"High ELA score ({ela_score:.2f}) — likely pixel manipulation")

    if ocr_conf < ocr_threshold:
        reasons.append(f"Low OCR confidence ({ocr_conf:.2f}) — text mismatch / possible overlay")

    if len(ocr_result.get("warnings", [])) > 0:
        reasons += ocr_result["warnings"]

    if len(reasons) > 0:
        if ela_score > 30:
            verdict = "Tampered / Suspicious"
        else:
            verdict = "Genuine"


    return authenticity, verdict, reasons



import json
from openai import OpenAI

client = OpenAI(api_key="YOUR_API_KEY")

def run_ai_text_analysis(ocr_text):
    prompt = f"""
    You are an expert document fraud analyst. Analyze the following text extracted from a document.

    Text:
    {ocr_text}

    Check for:
    - inconsistent fields
    - mismatched numbers or dates
    - grammar that suggests tampering
    - unnatural formatting
    - missing stamps or typical phrases
    - suspicious edits

    Respond ONLY in this JSON format:
    {{
        "ai_verdict": "",
        "confidence": 0,
        "issues": []
    }}
    """

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )

    return json.loads(res.choices[0].message.content)
