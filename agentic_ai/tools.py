import os
import re
import json
import numpy as np
import mysql.connector
from PIL import Image
from dotenv import load_dotenv
from langchain_core.tools import tool
from rag import corrective_rag_search

load_dotenv()

_vision_model = None
_class_names = None

def _load_vision_artifacts():
    global _vision_model, _class_names
    if _vision_model is None:
        import tensorflow as tf
        model_path = os.path.join(os.path.dirname(__file__), "models", "crop_disease_model.keras")
        classes_path = os.path.join(os.path.dirname(__file__), "models", "class_names.json")
        if not os.path.exists(model_path) or not os.path.exists(classes_path):
            raise FileNotFoundError("Missing model files in agentic_ai/models/.")
        _vision_model = tf.keras.models.load_model(model_path)
        with open(classes_path, "r", encoding="utf-8") as f:
            _class_names = json.load(f)
    return _vision_model, _class_names

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("DB_NAME", "agricare"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASS", "")
    )

@tool
def classify_leaf_image(image_path: str) -> str:
    """Analyze a crop leaf/plant image using the trained MobileNetV2 CNN combined with Multimodal Vision verification across all 6 AgriCare crops."""
    try:
        if not image_path or not os.path.exists(image_path):
            return f"ToolError: Image file not found at '{image_path}'."

        # 1. Local MobileNetV2 CNN Prediction (Baseline & Automatic Fallback)
        model, class_names = _load_vision_artifacts()
        img = Image.open(image_path).convert("RGB").resize((224, 224))
        arr = (np.array(img, dtype=np.float32) / 127.5) - 1.0
        preds = model.predict(np.expand_dims(arr, axis=0), verbose=0)[0]
        top_idx = int(np.argmax(preds))
        cnn_disease = class_names[top_idx].replace("___", " - ").replace("_", " ")
        cnn_confidence = round(float(preds[top_idx]) * 100.0, 2)

        # 2. Primary Field-Accurate Multimodal Vision Assessment (Cotton, Maize, Potato, Rice, Sugarcane, Wheat)
        final_disease = cnn_disease
        final_confidence = cnn_confidence
        symptoms_summary = "Local CNN baseline prediction used."

        gemini_key = os.getenv("GEMINI_API_KEY")
        if gemini_key:
            try:
                from google import genai
                client = genai.Client(api_key=gemini_key)
                pil_img = Image.open(image_path).convert("RGB")
                prompt = (
                    "You are an expert plant pathologist for AgriCare (core crops: Cotton, Maize, Potato, Rice, Sugarcane, Wheat). "
                    "Inspect this crop/leaf/cob image carefully and return ONLY a valid JSON object with these exact keys:\n"
                    '{"crop": "CropName", "disease": "CropName - Specific Disease Name (or Healthy)", '
                    '"confidence": 92.5, "symptoms": "1-2 sentence concise description of visible symptoms"}'
                )

                raw_reply = ""
                last_err = None
                for g_model in ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.0-flash"]:
                    try:
                        resp = client.models.generate_content(
                            model=g_model,
                            contents=[pil_img, prompt],
                        )
                        raw_reply = (resp.text or "").strip()
                        if raw_reply:
                            break
                    except Exception as me:
                        last_err = me
                        continue

                if not raw_reply:
                    raise RuntimeError(str(last_err) if last_err else "Empty response from Gemini Vision.")

                match = re.search(r"\{.*\}", raw_reply, re.DOTALL)
                parsed = json.loads(match.group(0) if match else raw_reply)
                if parsed.get("disease"):
                    final_disease = str(parsed["disease"]).strip()
                if parsed.get("confidence") is not None:
                    final_confidence = round(float(parsed["confidence"]), 2)
                symptoms_summary = str(parsed.get("symptoms", "")).strip()
            except Exception as ve:
                symptoms_summary = f"Vision refinement note: {str(ve)}"

        return json.dumps({
            "predicted_disease": final_disease,
            "confidence_percent": final_confidence,
            "visible_symptoms": symptoms_summary,
            "cnn_predicted_disease": cnn_disease,
            "cnn_confidence_percent": cnn_confidence,
            "requires_human_verification": True
        })
    except Exception as e:
        return f"ToolError in classify_leaf_image: {str(e)}"

@tool
def get_farmer_farm_history(user_id: int) -> str:
    """Fetch a farmer's registered farms, planted crops, and recent problem reports from the AgriCare MySQL database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT f.farm_name, f.location, f.area, c.crop_name, fc.planting_date
            FROM farms f
            LEFT JOIN farm_crops fc ON f.farm_id = fc.farm_id
            LEFT JOIN crops c ON fc.crop_id = c.crop_id
            WHERE f.user_id = %s
        """, (user_id,))
        farms = cursor.fetchall()

        cursor.execute("""
            SELECT report_id, crop_name, report_date, status
            FROM farmer_report_summary
            WHERE user_id = %s
            ORDER BY report_date DESC LIMIT 5
        """, (user_id,))
        reports = cursor.fetchall()
        cursor.close()
        conn.close()
        return json.dumps({"user_id": user_id, "farms": farms, "recent_reports": reports}, default=str)
    except Exception as e:
        return f"ToolError in get_farmer_farm_history: {str(e)}"

@tool
def crag_agronomy_search(query: str) -> str:
    """Perform Corrective RAG (CRAG) search over AgriCare agronomic guidelines with automated relevance grading."""
    try:
        result = corrective_rag_search(query)
        return json.dumps(result)
    except Exception as e:
        return f"ToolError in crag_agronomy_search: {str(e)}"

@tool
def lookup_official_diseases(crop_name: str) -> str:
    """Look up official crop diseases, symptoms, and prevention methods from the AgriCare MySQL diseases catalog."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT d.disease_id, c.crop_name, d.disease_name, d.symptoms, d.prevention
            FROM diseases d
            JOIN crops c ON d.crop_id = c.crop_id
            WHERE c.crop_name LIKE %s
        """, (f"%{crop_name}%",))
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return json.dumps(rows if rows else {"message": f"No catalog diseases for '{crop_name}'"}, default=str)
    except Exception as e:
        return f"ToolError in lookup_official_diseases: {str(e)}"

@tool
def save_ai_draft_for_review(report_id: int, predicted_disease: str, confidence_score: float, draft_advice: str) -> str:
    """Persist an AI disease assessment and advisory draft into MySQL ai_predictions table in Pending Approval state."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO ai_predictions (report_id, predicted_disease, confidence_score, agent_draft_advice, approval_status)
            VALUES (%s, %s, %s, %s, 'Pending Approval')
            ON DUPLICATE KEY UPDATE
                predicted_disease = VALUES(predicted_disease),
                confidence_score = VALUES(confidence_score),
                agent_draft_advice = VALUES(agent_draft_advice),
                approval_status = 'Pending Approval'
        """, (report_id, predicted_disease, confidence_score, draft_advice))
        conn.commit()
        cursor.close()
        conn.close()
        return json.dumps({"saved": True, "report_id": report_id, "approval_status": "Pending Approval"})
    except Exception as e:
        return f"ToolError in save_ai_draft_for_review: {str(e)}"

ALL_TOOLS = [
    classify_leaf_image,
    get_farmer_farm_history,
    crag_agronomy_search,
    lookup_official_diseases,
    save_ai_draft_for_review,
]