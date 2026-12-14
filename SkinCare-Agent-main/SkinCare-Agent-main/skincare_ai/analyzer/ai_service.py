"""
AI Service for AI SkinCare Advisor.
Strictly validates human face detection before performing analysis.
If no face is detected or if the image is black/blank/too dark,
it returns a clear error and rejects the upload.
Maintains an in-memory audit log of all API transactions for the /api/ inspection dashboard.
"""

import os
import re
import json
import base64
import io
import time
import urllib.parse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import requests
from PIL import Image, ImageStat
import numpy as np
import cv2

# Load environment variables from .env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

# In-memory transaction log for admin inspection (max 30 items)
API_CALL_LOGS = []


def validate_image_quality(image_bytes):
    """
    Performs comprehensive computer-vision quality checks before passing to AI:
    1. Min resolution check (at least 120x120px)
    2. Underexposed / darkness check (mean brightness < 22)
    3. Overexposed / blown-out check (mean brightness > 240 and low contrast)
    4. Blank / solid color / covered camera (standard deviation < 12)
    5. Severe blur / out-of-focus check (OpenCV Laplacian variance < 20)
    Returns: (is_valid: bool, error_message: str or None, metrics: dict)
    """
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        width, height = pil_img.size

        if width < 120 or height < 120:
            return False, "Photo resolution is too small to inspect facial skin properly. Please upload a higher resolution photo.", {"resolution": f"{width}x{height}"}

        np_arr = np.array(pil_img)
        gray = cv2.cvtColor(np_arr, cv2.COLOR_RGB2GRAY)

        mean_brightness = float(np.mean(gray))
        std_contrast = float(np.std(gray))
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        metrics = {
            "resolution": f"{width}x{height}",
            "mean_brightness": round(mean_brightness, 1),
            "std_contrast": round(std_contrast, 1),
            "laplacian_var": round(laplacian_var, 1)
        }

        # 1. Darkness / Underexposed
        if mean_brightness < 22.0:
            return False, "The photo is too dark or poorly lit. The AI cannot inspect your skin in dim lighting. Please take a photo in a bright room or facing natural daylight.", metrics

        # 2. Overexposed / Washed out by harsh flash
        if mean_brightness > 240.0 and std_contrast < 25.0:
            return False, "The photo is overexposed or washed out by bright flash/light. Please retake the photo without harsh direct flash.", metrics

        # 3. Blank or solid color (covered lens, solid wall, plain screen)
        if std_contrast < 12.0:
            return False, "The photo appears blank, solid, or obstructed (e.g. finger covering the lens). Please ensure your face is clearly in view.", metrics

        # 4. Severe blur or motion blur
        if laplacian_var < 20.0:
            return False, "The photo is too blurry or out of focus. The AI requires a sharp, clear photo to inspect skin texture and pores. Please hold your camera steady and retake.", metrics

        return True, None, metrics

    except Exception as e:
        return False, f"Invalid or unreadable image file: {e}", {"error": str(e)}


def generate_skin_diagnostic_overlays(image_bytes):
    """
    Performs real computer vision skin diagnostics on the user's uploaded photo:
    - Detects face ROI.
    - Generates Redness Erythema Heatmap (transparent PNG).
    - Generates Specular T-Zone Oiliness/Shine Map (transparent PNG).
    - Generates Micro-Texture & Pore Density Map (transparent PNG).
    - Identifies exact coordinate hotspots for blemishes/papules with anatomical zones.
    Returns: (overlays_dict, blemish_spots_list, diagnostic_summary)
    """
    try:
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return {}, [], {}

        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Detect Face ROI
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)

        if len(faces) > 0:
            fx, fy, fw, fh = faces[0]
        else:
            # Fallback to center 60% of image
            fw, fh = int(w * 0.6), int(h * 0.6)
            fx, fy = int(w * 0.2), int(h * 0.2)

        face_roi = img[fy:fy+fh, fx:fx+fw]
        face_gray = gray[fy:fy+fh, fx:fx+fw]

        # 1. Real Redness / Erythema Heatmap (Thermal Red/Orange)
        b, g, r = cv2.split(face_roi.astype(float))
        red_idx = (r - g) / (r + g + 1.0)
        red_norm = np.clip((red_idx - 0.08) * 320, 0, 255).astype(np.uint8)
        red_color = cv2.applyColorMap(red_norm, cv2.COLORMAP_JET)
        
        red_rgba = np.zeros((h, w, 4), dtype=np.uint8)
        alpha_red = np.clip(red_norm.astype(float) * 0.75, 0, 185).astype(np.uint8)
        red_roi_rgba = cv2.merge([red_color[:, :, 0], red_color[:, :, 1], red_color[:, :, 2], alpha_red])
        red_rgba[fy:fy+fh, fx:fx+fw] = cv2.GaussianBlur(red_roi_rgba, (15, 15), 0)
        
        _, red_buf = cv2.imencode('.png', red_rgba)
        redness_heatmap_uri = 'data:image/png;base64,' + base64.b64encode(red_buf).decode('utf-8')

        # 2. Real Specular Oiliness / T-Zone Shine Map (Glowing Gold/Cyan)
        hsv = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
        shine_mask = ((hsv[:, :, 2] > 185) & (hsv[:, :, 1] < 110)).astype(np.uint8) * 255
        shine_rgba = np.zeros((h, w, 4), dtype=np.uint8)
        shine_color = np.zeros_like(face_roi)
        shine_color[:] = [245, 215, 50]  # glowing cyan-gold
        alpha_shine = np.clip(cv2.GaussianBlur(shine_mask, (19, 19), 0).astype(float) * 0.65, 0, 175).astype(np.uint8)
        shine_roi_rgba = cv2.merge([shine_color[:, :, 0], shine_color[:, :, 1], shine_color[:, :, 2], alpha_shine])
        shine_rgba[fy:fy+fh, fx:fx+fw] = shine_roi_rgba
        
        _, shine_buf = cv2.imencode('.png', shine_rgba)
        oiliness_heatmap_uri = 'data:image/png;base64,' + base64.b64encode(shine_buf).decode('utf-8')

        # 3. Micro-Texture & Pore Density Heatmap (Indigo / Violet)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        tophat = cv2.morphologyEx(face_gray, cv2.MORPH_TOPHAT, kernel)
        pore_norm = np.clip(tophat.astype(float) * 2.8, 0, 255).astype(np.uint8)
        pore_color = cv2.applyColorMap(pore_norm, cv2.COLORMAP_MAGMA)
        
        pore_rgba = np.zeros((h, w, 4), dtype=np.uint8)
        alpha_pore = np.clip(pore_norm.astype(float) * 0.65, 0, 170).astype(np.uint8)
        pore_roi_rgba = cv2.merge([pore_color[:, :, 0], pore_color[:, :, 1], pore_color[:, :, 2], alpha_pore])
        pore_rgba[fy:fy+fh, fx:fx+fw] = cv2.GaussianBlur(pore_roi_rgba, (9, 9), 0)
        
        _, pore_buf = cv2.imencode('.png', pore_rgba)
        pores_heatmap_uri = 'data:image/png;base64,' + base64.b64encode(pore_buf).decode('utf-8')

        # 4. Precise Blemish Hotspot Detection via Difference of Gaussians (DoG)
        g1 = cv2.GaussianBlur(face_gray, (3, 3), 0)
        g2 = cv2.GaussianBlur(face_gray, (17, 17), 0)
        dog = cv2.subtract(g2, g1)
        _, thresh = cv2.threshold(dog, 18, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        blemish_spots = []
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
            area = cv2.contourArea(c)
            if 6 < area < 480:
                (cx, cy), radius = cv2.minEnclosingCircle(c)
                abs_x, abs_y = fx + cx, fy + cy
                rel_x, rel_y = round(abs_x / w * 100, 1), round(abs_y / h * 100, 1)

                zone = "Cheek"
                if rel_y < 42:
                    zone = "Forehead"
                elif rel_y > 68:
                    zone = "Chin / Jawline"
                elif rel_x < 42:
                    zone = "Right Cheek"
                elif rel_x > 58:
                    zone = "Left Cheek"
                else:
                    zone = "Nose / T-Zone"

                blemish_spots.append({
                    "id": len(blemish_spots) + 1,
                    "x": float(rel_x),
                    "y": float(rel_y),
                    "radius": float(round(radius, 1)),
                    "zone": zone,
                    "type": "Surface Blemish" if radius < 8 else "Active Inflamed Spot",
                    "severity": "Mild" if radius < 8 else "Moderate"
                })

        overlays = {
            "redness_heatmap": redness_heatmap_uri,
            "oiliness_heatmap": oiliness_heatmap_uri,
            "pores_heatmap": pores_heatmap_uri,
            "has_overlays": True
        }

        return overlays, blemish_spots, {
            "total_blemishes_detected": len(blemish_spots),
            "face_detected": len(faces) > 0,
            "face_box": {
                "x": round(fx / w * 100, 1),
                "y": round(fy / h * 100, 1),
                "w": round(fw / w * 100, 1),
                "h": round(fh / h * 100, 1)
            }
        }

    except Exception as e:
        print(f"[Overlay Generation Warning]: {e}")
        return {}, [], {}


def get_api_status():
    """Returns current health status and inspection telemetry for the admin."""
    api_key = os.getenv('AI_API_KEY') or os.getenv('GEMINI_API_KEY') or os.getenv('OPENAI_API_KEY')
    
    masked_key = "None"
    if api_key:
        if len(api_key) > 12:
            masked_key = f"{api_key[:8]}...{api_key[-4:]}"
        else:
            masked_key = f"{api_key[:3]}..."

    provider = "Google Gemini"
    if api_key and api_key.startswith('sk-') and not os.getenv('GEMINI_API_KEY'):
        provider = "OpenAI"

    return {
        "status": "Online & Ready" if api_key else "Missing API Key",
        "provider": provider,
        "active_model": "gemini-3.5-flash-lite (primary) / gemini-3.6-flash (fallback)",
        "api_key_configured": bool(api_key),
        "api_key_masked": masked_key,
        "total_calls": len(API_CALL_LOGS),
        "recent_logs": list(reversed(API_CALL_LOGS[-25:]))
    }


def _record_api_log(status, latency_ms, skin_type, concerns, prompt_sent, raw_response, model_used, face_detected=True, error_msg=None):
    """Stores an API transaction into the inspection log."""
    log_entry = {
        "id": f"REQ-{len(API_CALL_LOGS) + 1:04d}",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": status,  # "SUCCESS", "REJECTED (NO FACE)", "ERROR"
        "latency_ms": round(latency_ms, 1),
        "skin_type": skin_type,
        "concerns": concerns,
        "face_detected": face_detected,
        "model_used": model_used,
        "prompt_sent": prompt_sent,
        "raw_response": raw_response,
        "error_message": error_msg
    }
    API_CALL_LOGS.append(log_entry)
    if len(API_CALL_LOGS) > 40:
        API_CALL_LOGS.pop(0)


def analyze_skin_and_recommend(image_data_uri, skin_type='combination', concerns=None):
    """
    1. Pre-validates image resolution, brightness, contrast, and blurriness using OpenCV.
    2. Sends the image to Google Gemini Vision with strict quality and face-detection instructions.
    3. If no face is detected or image is substandard, immediately rejects with an explicit error.
    4. Only when a real human face is clearly visible, returns the diagnosis and recommended products.
    """
    start_time = time.time()
    concerns = [c.lower().strip() for c in (concerns or [])]
    api_key = os.getenv('AI_API_KEY') or os.getenv('GEMINI_API_KEY') or os.getenv('OPENAI_API_KEY')

    if not image_data_uri:
        err = "No image was provided. Please upload or take a photo of your face."
        _record_api_log("REJECTED", 0, skin_type, concerns, "None", {}, "Pre-validator", False, err)
        return {"error": "no_image_provided", "message": err}

    # Step 1: Pre-validation via OpenCV / Computer Vision
    try:
        b64_str = image_data_uri.split(',', 1)[1] if ',' in image_data_uri else image_data_uri
        image_bytes = base64.b64decode(b64_str)
        is_valid, quality_err, metrics = validate_image_quality(image_bytes)
        
        if not is_valid:
            # Take deliberate time for realistic biometric assessment
            time.sleep(1.2)
            latency = (time.time() - start_time) * 1000
            _record_api_log("REJECTED (IMAGE QUALITY)", latency, skin_type, concerns, f"Pre-check metrics: {metrics}", metrics, "OpenCV-QualityValidator", False, quality_err)
            return {"error": "poor_image_quality", "message": quality_err}
    except Exception as e:
        print(f"[Image Pre-check Warning]: {e}")

    # Step 2: Call Gemini Vision with strict face verification
    api_result = None
    prompt_used = ""
    model_used = "gemini-3.5-flash-lite"
    
    if api_key:
        try:
            if api_key.startswith('sk-') and not os.getenv('GEMINI_API_KEY'):
                model_used = "gpt-4o-mini"
                api_result, prompt_used = _call_openai_full(api_key, image_data_uri, skin_type, concerns)
            else:
                api_result, prompt_used, model_used = _call_gemini_full(api_key, image_data_uri, skin_type, concerns)
        except Exception as e:
            print(f"[AI Service API Error]: {e}")

    # Ensure a thorough, deliberate scan pacing
    elapsed = time.time() - start_time
    if elapsed < 2.0:
        time.sleep(2.0 - elapsed)

    latency = (time.time() - start_time) * 1000

    # Check if Gemini detected no face or poor image quality
    if api_result and 'error' in api_result:
        err_msg = api_result.get('message', "No human face was detected in this photo. Please upload a clear photo of your face with good lighting.")
        _record_api_log("REJECTED (AI VISION)", latency, skin_type, concerns, prompt_used, api_result, model_used, False, err_msg)
        return {
            "error": api_result.get('error', 'poor_image_quality'),
            "message": err_msg
        }

    # If API succeeded and found a face, format and return the results with real CV overlays
    if api_result and 'products' in api_result and len(api_result['products']) > 0:
        _record_api_log("SUCCESS (FACE DETECTED)", latency, skin_type, concerns, prompt_used, api_result, model_used, True, None)
        
        # Run Real Computer Vision Skin Diagnostics (Heatmaps & Spot Coordinates)
        overlays, blemish_spots, diag_summary = generate_skin_diagnostic_overlays(image_bytes)

        analysis = {
            "acne_likelihood": api_result.get('acne_likelihood', 25),
            "redness_level": api_result.get('redness_level', 20),
            "dark_spots_level": api_result.get('dark_spots_level', 20),
            "oiliness_level": api_result.get('oiliness_level', 35),
            "affected_zones": api_result.get('affected_zones', ["T-zone", "cheeks"]),
            "notes": api_result.get('notes', "Surface visual assessment completed."),
            "diag_summary": diag_summary,
            "blemish_count": len(blemish_spots)
        }
        
        products = []
        for p in api_result.get('products', []):
            name = p.get('name', 'Skincare Product')
            query = urllib.parse.quote_plus(name)
            raw_cat = p.get('category') or p.get('step', 'Recommended Product')
            clean_cat = re.sub(r'^step\s*\d*[\s:\-–]*', '', raw_cat, flags=re.IGNORECASE).strip()
            if not clean_cat:
                clean_cat = "Recommended Product"

            products.append({
                "category": clean_cat,
                "step": clean_cat,
                "brand": p.get('brand', 'Recommended Brand'),
                "name": name,
                "key_ingredient": p.get('key_ingredient', 'Active Ingredient'),
                "purpose": p.get('purpose', 'Targeted skin treatment.'),
                "price": p.get('price', '₹399 approx'),
                "availability": p.get('availability', 'Available on Nykaa, Amazon.in, Tira'),
                "buy_url": p.get('buy_url') or f"https://www.nykaa.com/search/result/?q={query}",
                "icon": p.get('icon', '✨')
            })

        return {
            "analysis": analysis,
            "products": products,
            "overlays": overlays,
            "blemish_spots": blemish_spots,
            "food_tips": api_result.get('food_tips') or _default_food_tips(concerns)
        }

    # If the API was offline/failed and we could not verify a face
    err = "Unable to verify facial characteristics. Please ensure you are uploading a clear photo of your face."
    _record_api_log("FAILED", latency, skin_type, concerns, prompt_used, api_result or {}, model_used, False, err)
    return {
        "error": "analysis_failed",
        "message": err
    }


def _call_gemini_full(api_key, image_data_uri, skin_type, concerns):
    """
    Calls Google Gemini Vision with strict instructions to fail if no face is detected.
    Returns: (parsed_json, prompt_string, model_name)
    """
    mime_type = 'image/jpeg'
    b64_data = image_data_uri
    if ',' in image_data_uri:
        header, b64_data = image_data_uri.split(',', 1)
        if 'image/png' in header:
            mime_type = 'image/png'
        elif 'image/webp' in header:
            mime_type = 'image/webp'

    concerns_text = ", ".join(concerns) if concerns else "General skin maintenance"

    prompt = f"""You are a specialized cosmetic dermatology AI assistant.
Inspect the uploaded image thoroughly and take time to carefully scan the facial surface.

CRITICAL QUALITY & FACE VERIFICATION RULES:
1. STRICT IMAGE REJECTION:
   You MUST immediately reject this image if ANY of the following apply:
   a) NOT A HUMAN FACE: Image contains pets, animals, cartoons, anime, sketches, drawings, random objects, clothing, food, scenery, or body parts without a visible face.
   b) SEVERELY BLURRY / OUT OF FOCUS: The photo is too blurry, pixelated, or shaken to discern skin texture and facial features.
   c) UNREADABLE LIGHTING: The lighting is pitch dark, heavily shadowed so features are hidden, or completely blown out by harsh flash.
   d) OBSCURED FACE: The face is heavily blocked by sunglasses, masks, veils, or hands covering the eyes, nose, or mouth.

   IF THE IMAGE MEETS ANY OF THE ABOVE CONDITIONS:
   STOP IMMEDIATELY AND RETURN ONLY THIS JSON:
   {{"error": "poor_image_quality", "message": "The photo cannot be analyzed: please provide a clear, sharp, well-lit photo of your face looking directly into the camera."}}

2. NEVER FABRICATE OR GUESS:
   Under NO circumstances should you invent scores, diagnose concerns, or recommend products if the image does not clearly depict a living human face.

3. ONLY IF A REAL HUMAN FACE IS CLEARLY & SHARPLY VISIBLE:
   Carefully examine the surface characteristics across the forehead, cheeks, nose, and chin.
   User Stated Skin Type: {skin_type}
   User Stated Concerns: {concerns_text}
   Prescribe 3-4 real, top-rated skincare products available in India (Nykaa, Amazon.in) that directly address the user's concerns.
   DO NOT format the products as numbered steps (do NOT use "Step 1", "Step 2", etc.). Just recommend each product directly with its category (e.g. Cleanser, Face Serum, Moisturizer, Sunscreen).

   Return JSON with this structure:
   {{
     "acne_likelihood": <0-100>,
     "redness_level": <0-100>,
     "dark_spots_level": <0-100>,
     "oiliness_level": <0-100>,
     "affected_zones": ["zone1", "zone2"],
     "notes": "one neutral plain sentence describing visible characteristics",
     "products": [
       {{
         "category": "Cleanser / Face Serum / Moisturizer / Sunscreen",
         "brand": "Brand Name",
         "name": "Exact Product Name",
         "key_ingredient": "Active ingredients",
         "purpose": "Why it addresses the problem",
         "price": "₹399",
         "availability": "Available on Nykaa, Amazon.in",
         "icon": "🧴"
       }}
     ],
     "food_tips": {{
       "eat_more": [{{"food": "Food name", "source": "Source", "benefit": "Benefit"}}],
       "minimize": [{{"food": "Food name", "impact": "Impact"}}],
       "hydration_tip": "Hydration advice"
     }}
   }}

Respond ONLY with valid JSON."""

    models_to_try = ['gemini-3.5-flash-lite', 'gemini-3.6-flash', 'gemini-3.5-flash']
    for model in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64_data}}
                ]
            }],
            "generationConfig": {"temperature": 0.1, "response_mime_type": "application/json"}
        }
        try:
            resp = requests.post(url, json=payload, timeout=25)
            if resp.status_code == 200:
                raw_text = resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
                if raw_text.startswith('```'):
                    raw_text = raw_text.split('```')[1]
                    if raw_text.startswith('json'):
                        raw_text = raw_text[4:]
                return json.loads(raw_text.strip()), prompt, model
        except Exception as err:
            print(f"[Gemini Model {model} Error]: {err}")
            continue

    return None, prompt, "gemini-all-failed"


def _call_openai_full(api_key, image_data_uri, skin_type, concerns):
    """Calls OpenAI-compatible vision model with strict face verification."""
    prompt = f"Check image for clear human face. If no face or dark, return {{'error': 'no_face_detected', 'message': '...'}}. Otherwise diagnose {skin_type} skin ({concerns}) and recommend 4 Indian products. Return JSON."
    headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
    payload = {
        'model': 'gpt-4o-mini',
        'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': prompt}, {'type': 'image_url', 'image_url': {'url': image_data_uri}}]}],
        'temperature': 0.1
    }
    resp = requests.post('https://api.openai.com/v1/chat/completions', json=payload, headers=headers, timeout=25)
    resp.raise_for_status()
    raw = resp.json()['choices'][0]['message']['content'].strip()
    if raw.startswith('```'):
        raw = raw.split('```')[1]
        if raw.startswith('json'):
            raw = raw[4:]
    return json.loads(raw.strip()), prompt, "gpt-4o-mini"


def _default_am_routine():
    return [
        {"step_num": "1", "title": "Gentle Cleanse", "desc": "Cleanse face to remove overnight oils."},
        {"step_num": "2", "title": "Active Treatment Serum", "desc": "Apply targeted serum onto clean skin."},
        {"step_num": "3", "title": "Barrier Moisturizer", "desc": "Apply moisturizer while face is slightly damp."},
        {"step_num": "4", "title": "SPF 50+ Sunscreen", "desc": "Apply broad-spectrum sunscreen as the final step."}
    ]


def _default_pm_routine():
    return [
        {"step_num": "1", "title": "Evening Cleansing", "desc": "Wash thoroughly to dissolve daytime sunscreen, dust, and sebum."},
        {"step_num": "2", "title": "Targeted Active Care", "desc": "Apply treatment serum over clean, dry skin."},
        {"step_num": "3", "title": "Night Recovery Cream", "desc": "Lock in hydration with moisturizer before bed."}
    ]


def _default_food_tips(concerns):
    return {
        "eat_more": [
            {"food": "Amla & Citrus Fruits", "source": "Fresh Amla juice, oranges", "benefit": "Natural Vitamin C protects collagen."},
            {"food": "Omega-3 Seeds", "source": "Flaxseeds, walnuts, chia seeds", "benefit": "Strengthens cellular lipid walls and curbs inflammation."},
            {"food": "Probiotic Indian Curd", "source": "Fresh homemade curd or buttermilk", "benefit": "Supports healthy gut microbiome directly linked to clearer skin."}
        ],
        "minimize": [
            {"food": "Refined Sugars & Maida", "impact": "High glycemic foods trigger sebum spikes."},
            {"food": "Deeply Fried Street Snacks", "impact": "Trans-fats increase cellular oxidative inflammation."},
            {"food": "Excess Commercial Dairy", "impact": "Can elevate hormonal breakout congestion."}
        ],
        "hydration_tip": "Drink 2.5 to 3 liters of water daily to maintain skin cellular hydration."
    }
