FastAPI Grounded Summarisation Prototype

Quickstart

1. Create a venv and install dependencies:
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt

2. Load data:
   python load_data.py "C:\\Users\\jojha\\Downloads\\gold_reviews.csv"
   python load_data.py "C:\\Users\\jojha\\Downloads\\test_reviews.csv"

3. Run server:
   uvicorn main:app --reload

Endpoints
- POST /ingest  -> ingest single batch (JSON)
- GET /batches  -> list batches
- POST /summarize -> create draft, evaluate (heuristic), and route
- GET /drafts -> list drafts

Judge
A heuristic judge (rule-based) computes faithfulness, balance, structure scores and applies a critical penalty for likely hallucinations when edge-case hints indicate risk.

Notes
- This is a prototype: the summariser is a naive extractor and the judge is heuristic. Replace with LLM-based components when ready.
