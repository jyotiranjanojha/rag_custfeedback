from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import Optional, List
from db import init_db, get_session, engine
from models import ReviewBatch, GroundedDraft, EvaluationResult, DeliveryPayload
from sqlmodel import Session, select
from judge import heuristic_judge
import re

app = FastAPI(title="Grounded Summarisation Pipeline (Prototype)")

class IngestRequest(BaseModel):
    product_id: str
    product_name: str
    category: Optional[str] = None
    total_reviews: Optional[int] = None
    avg_rating: Optional[float] = None
    test_case_type: Optional[str] = None
    edge_case_description: Optional[str] = None
    reviews_text: Optional[str] = None

class SummarizeRequest(BaseModel):
    batch_id: int
    max_reviews: Optional[int] = 5

@app.on_event("startup")
def on_startup():
    init_db()

@app.post("/ingest", response_model=dict)
def ingest(req: IngestRequest):
    batch = ReviewBatch.from_orm(req)
    with Session(engine) as session:
        session.add(batch)
        session.commit()
        session.refresh(batch)
    return {"batch_id": batch.id}

@app.get("/batches", response_model=List[dict])
def list_batches():
    with Session(engine) as session:
        batches = session.exec(select(ReviewBatch)).all()
        return [b.dict() for b in batches]

def naive_summarize(reviews_text: str, max_reviews: int = 5) -> str:
    # split by '|' which separates reviews and extract first sentence of each
    parts = [p.strip() for p in re.split(r"\|", reviews_text) if p.strip()]
    snippets = []
    for p in parts[:max_reviews]:
        # remove leading "Review X (N stars):" if present
        p = re.sub(r"Review \d+ \(\d+ stars\):", "", p).strip()
        first_sent = re.split(r"(?<=[.!?])\s+", p)[0]
        snippets.append(first_sent)
    return " ".join(snippets)

@app.post("/summarize", response_model=dict)
def summarize(req: SummarizeRequest):
    with Session(engine) as session:
        batch = session.get(ReviewBatch, req.batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="batch not found")
        summary_text = naive_summarize(batch.reviews_text or "", req.max_reviews)
        draft = GroundedDraft(batch_id=batch.id, summary_text=summary_text)
        session.add(draft)
        session.commit()
        session.refresh(draft)

        # evaluate using heuristic judge
        eval_res = heuristic_judge(summary_text, batch.dict())
        evaluation = EvaluationResult(
            draft_id=draft.id,
            faithfulness_score=eval_res["faithfulness_score"],
            balance_score=eval_res["balance_score"],
            structure_score=eval_res["structure_score"],
            critical_penalty=eval_res["critical_penalty"],
            overall_score=eval_res["overall_score"],
            details=str(eval_res.get("parsed", {})),
        )
        session.add(evaluation)
        session.commit()
        session.refresh(evaluation)

        # routing
        overall = eval_res["overall_score"]
        if overall >= 85:
            tier = "Tier 1"
            routed_to = "Product Manager"
        elif overall >= 70:
            tier = "Tier 2"
            routed_to = "Product Manager (flagged)"
        else:
            tier = "Tier 3"
            routed_to = "Human Review Queue"

        payload = DeliveryPayload(draft_id=draft.id, tier=tier, routed_to=routed_to)
        session.add(payload)
        session.commit()
        session.refresh(payload)

        return {
            "draft_id": draft.id,
            "summary": summary_text,
            "evaluation": {
                "faithfulness": evaluation.faithfulness_score,
                "balance": evaluation.balance_score,
                "structure": evaluation.structure_score,
                "critical_penalty": evaluation.critical_penalty,
                "overall": evaluation.overall_score,
            },
            "routing": {"tier": payload.tier, "routed_to": payload.routed_to},
        }

@app.get("/drafts", response_model=List[dict])
def list_drafts():
    with Session(engine) as session:
        drafts = session.exec(select(GroundedDraft)).all()
        return [d.dict() for d in drafts]

# Simple HTML responses for browser workflow UI (no Jinja)

def render_index(batches):
    rows = "".join([f"<tr><td>{b['id']}</td><td>{b['product_name']} ({b['product_id']})</td><td>{b.get('category','')}</td><td>{b.get('avg_rating','')}</td><td><a href='/batch/{b['id']}'>Open</a></td></tr>" for b in batches])
    return f"""<!doctype html><html><head><meta charset='utf-8'/><title>Batches</title></head><body><h1>Review Batches</h1><table border='1' cellpadding='6'><thead><tr><th>ID</th><th>Product</th><th>Category</th><th>Avg Rating</th><th>Action</th></tr></thead><tbody>{rows}</tbody></table><p><a href='/docs'>API docs (swagger)</a></p></body></html>"""

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with Session(engine) as session:
        batches = session.exec(select(ReviewBatch)).all()
        batches = [b.dict() for b in batches]
    return HTMLResponse(content=render_index(batches))

def render_batch_html(batch, drafts):
    drafts_html = "".join([f"<li><a href='/draft/{d['id']}'>Draft {d['id']}</a> — {d.get('created_at')}</li>" for d in drafts]) or "<li>No drafts yet</li>"
    return f"""<!doctype html><html><head><meta charset='utf-8'/><title>Batch {batch['id']}</title></head><body><h1>{batch['product_name']} ({batch['product_id']})</h1><p>Category: {batch.get('category','')} | Avg Rating: {batch.get('avg_rating','')}</p><h2>Reviews</h2><pre style='white-space: pre-wrap; border:1px solid #ccc; padding:8px'>{batch.get('reviews_text','')}</pre><h3>Actions</h3><form action='/batch/{batch['id']}/summarize' method='post'><label>Max reviews to include: <input name='max_reviews' value='5'/></label><button type='submit'>Summarize & Evaluate</button></form><h2>Drafts</h2><ul>{drafts_html}</ul><p><a href='/'>Back</a></p></body></html>"""

@app.get("/batch/{batch_id}", response_class=HTMLResponse)
def view_batch(request: Request, batch_id: int):
    with Session(engine) as session:
        batch = session.get(ReviewBatch, batch_id)
        drafts = session.exec(select(GroundedDraft).where(GroundedDraft.batch_id==batch_id)).all()
        drafts = [d.dict() for d in drafts]
    if not batch:
        raise HTTPException(status_code=404, detail="batch not found")
    return HTMLResponse(content=render_batch_html(batch.dict(), drafts))

@app.post("/batch/{batch_id}/summarize")
def batch_summarize(batch_id: int, max_reviews: int = Form(5)):
    req = SummarizeRequest(batch_id=batch_id, max_reviews=max_reviews)
    _ = summarize(req)
    return RedirectResponse(url=f"/batch/{batch_id}", status_code=303)

def render_draft_html(draft, evaluation, payload):
    eval_html = "<p>No evaluation</p>"
    if evaluation:
        eval_html = f"<ul><li>Faithfulness: {evaluation.get('faithfulness_score', evaluation.get('faithfulness') if isinstance(evaluation, dict) else '')}</li><li>Balance: {evaluation.get('balance_score', evaluation.get('balance') if isinstance(evaluation, dict) else '')}</li><li>Structure: {evaluation.get('structure_score', evaluation.get('structure') if isinstance(evaluation, dict) else '')}</li><li>Critical penalty: {evaluation.get('critical_penalty','')}</li><li>Overall: {evaluation.get('overall_score', evaluation.get('overall') if isinstance(evaluation, dict) else '')}</li></ul>"
    routed = f"<p>Routed to: {payload.get('routed_to','')} ({payload.get('tier','')})</p>" if payload else ''
    return f"""<!doctype html><html><head><meta charset='utf-8'/><title>Draft {draft['id']}</title></head><body><h1>Draft {draft['id']}</h1><p>Batch: <a href='/batch/{draft['batch_id']}'>Batch {draft['batch_id']}</a></p><h2>Summary</h2><p>{draft.get('summary_text','')}</p><h2>Evaluation</h2>{eval_html}{routed}<p><a href='/batch/{draft['batch_id']}'>Back to batch</a></p></body></html>"""

@app.get("/draft/{draft_id}", response_class=HTMLResponse)
def view_draft(request: Request, draft_id: int):
    with Session(engine) as session:
        draft = session.get(GroundedDraft, draft_id)
        evalr = session.exec(select(EvaluationResult).where(EvaluationResult.draft_id==draft_id)).first()
        payload = session.exec(select(DeliveryPayload).where(DeliveryPayload.draft_id==draft_id)).first()
    if not draft:
        raise HTTPException(status_code=404, detail="draft not found")
    return HTMLResponse(content=render_draft_html(draft.dict(), (evalr.dict() if evalr else None), (payload.dict() if payload else None)))
