# 🌱 AgriCare — Agentic Crop Health & Advisory System

Full-stack PHP/MySQL agricultural portal integrated with a LangGraph Agentic AI assistant, Hybrid Vision pipeline (MobileNetV2 + Gemini Vision), Corrective RAG (CRAG), and Human-in-the-Loop (HITL) agronomist verification.

## Project Structure
- `admin/`, `farmer/`, `includes/`, `api/` — PHP & MySQL Web Portal + Session Verification
- `agentic_ai/` — LangGraph Agent, FastAPI Bridge, Streamlit UI, CRAG & Vision Tools
- `database/agricare.sql` — MySQL Database Schema & Sample Data

## Setup & Installation
1. **Database Setup:** Import `database/agricare.sql` into MySQL (`agricare` database).
2. **Environment Variables:** Copy `agentic_ai/.env.example` to `agentic_ai/.env` and add your API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `LANGCHAIN_API_KEY`).
3. **Python Environment:**
   ```bash
   cd agentic_ai
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt