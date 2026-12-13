import json
from fastapi import FastAPI
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from agent import agricare_graph
from tools import classify_leaf_image, save_ai_draft_for_review

app = FastAPI(title="AgriCare Agentic AI Bridge")

class ReportAnalyzeRequest(BaseModel):
    report_id: int
    user_id: int
    crop_name: str
    symptoms: str
    image_full_path: str | None = None

@app.post("/analyze-report")
def analyze_report(req: ReportAnalyzeRequest):
    predicted_disease = "No Image Provided"
    confidence = 0.0

    if req.image_full_path:
        raw_pred = classify_leaf_image.invoke({"image_path": req.image_full_path})
        if not raw_pred.startswith("ToolError"):
            parsed = json.loads(raw_pred)
            predicted_disease = parsed["predicted_disease"]
            confidence = parsed["confidence_percent"]

    prompt = (
        f"[Context: farmer_user_id={req.user_id}] "
        f"New report #{req.report_id} for crop '{req.crop_name}'. Symptoms: {req.symptoms}. "
        f"Vision model output: {predicted_disease} ({confidence}%). "
        f"Run CRAG search and official disease lookup, then draft concise advice for the human reviewer."
    )
    config = {"configurable": {"thread_id": f"php-report-{req.report_id}"}}
    result = agricare_graph.invoke({"messages": [HumanMessage(content=prompt)], "approved": False}, config)
    draft_advice = result["messages"][-1].content

    save_ai_draft_for_review.invoke({
        "report_id": req.report_id,
        "predicted_disease": predicted_disease,
        "confidence_score": confidence,
        "draft_advice": draft_advice,
    })

    return {"status": "ok", "predicted_disease": predicted_disease, "confidence": confidence}