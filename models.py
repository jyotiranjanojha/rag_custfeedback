from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime

class ReviewBatch(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: str
    product_name: str
    category: Optional[str] = None
    total_reviews: Optional[int] = None
    avg_rating: Optional[float] = None
    test_case_type: Optional[str] = None
    edge_case_description: Optional[str] = None
    reviews_text: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class GroundedDraft(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    batch_id: int
    summary_text: str
    confidence_score: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class EvaluationResult(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    draft_id: int
    faithfulness_score: Optional[float] = None
    balance_score: Optional[float] = None
    structure_score: Optional[float] = None
    critical_penalty: bool = False
    overall_score: Optional[float] = None
    details: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class CompiledPrompt(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    version: Optional[str] = None
    instructions: Optional[str] = None
    few_shot_examples: Optional[str] = None
    compiled_at: datetime = Field(default_factory=datetime.utcnow)

class DeliveryPayload(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    draft_id: int
    tier: Optional[str] = None
    routed_to: Optional[str] = None
    routed_at: Optional[datetime] = None
