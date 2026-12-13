from fastmcp import FastMCP
from tools import (
    classify_leaf_image,
    get_farmer_farm_history,
    crag_agronomy_search,
    lookup_official_diseases,
    save_ai_draft_for_review,
)

mcp = FastMCP("AgriCare-MCP-Server")

@mcp.tool()
def mcp_classify_leaf(image_path: str) -> str:
    """Classify crop leaf disease via trained MobileNetV2 vision model."""
    return classify_leaf_image.invoke({"image_path": image_path})

@mcp.tool()
def mcp_farmer_history(user_id: int) -> str:
    """Fetch farmer's farms, crops, and recent report history from MySQL."""
    return get_farmer_farm_history.invoke({"user_id": user_id})

@mcp.tool()
def mcp_crag_guidelines(query: str) -> str:
    """Search AgriCare agronomic guidelines using Corrective RAG."""
    return crag_agronomy_search.invoke({"query": query})

@mcp.tool()
def mcp_official_diseases(crop_name: str) -> str:
    """Fetch official crop diseases and prevention measures from MySQL."""
    return lookup_official_diseases.invoke({"crop_name": crop_name})

@mcp.tool()
def mcp_save_draft(report_id: int, predicted_disease: str, confidence_score: float, draft_advice: str) -> str:
    """Save AI diagnosis draft into MySQL for human reviewer approval."""
    return save_ai_draft_for_review.invoke({
        "report_id": report_id,
        "predicted_disease": predicted_disease,
        "confidence_score": confidence_score,
        "draft_advice": draft_advice,
    })

if __name__ == "__main__":
    mcp.run()