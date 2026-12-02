"""Typed contracts shared by agents, workers, APIs, and the learning loop."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SourceEvidence(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str
    url: str
    content: str = ""
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    credibility_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ResearchResult(BaseModel):
    topic: str
    sources: List[SourceEvidence] = Field(default_factory=list)
    insights: List[str] = Field(default_factory=list)
    summary: str = ""
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)


class DraftResult(BaseModel):
    topic: str
    content: str
    word_count: int = Field(default=0, ge=0)
    writing_style: str = "professional"
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)


class EditResult(BaseModel):
    topic: str
    original_content: str
    edited_content: str
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    editing_report: Dict[str, Any] = Field(default_factory=dict)


class ContentJobRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    target_length: int = Field(default=1500, ge=300, le=10000)
    writing_style: str = Field(default="professional", max_length=50)
    target_quality: float = Field(default=0.85, ge=0.0, le=1.0)
    research_depth: str = Field(default="comprehensive", max_length=50)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FeedbackEvent(BaseModel):
    job_id: str
    source: str = Field(description="author, editor, audience, or system")
    signal: str = Field(description="quality, factuality, usefulness, retention, click, etc.")
    value: float = Field(ge=-1.0, le=1.0)
    label: Optional[str] = None
    comment: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PolicyCandidate(BaseModel):
    name: str
    kind: str = Field(description="prompt, rubric, retrieval, routing, or safety")
    version: str
    configuration: Dict[str, Any]
    created_from_feedback_ids: List[str] = Field(default_factory=list)


class CandidateRequest(BaseModel):
    active_policy: Dict[str, Any]
    feedback: List[FeedbackEvent] = Field(default_factory=list)
    feedback_ids: List[str] = Field(default_factory=list)


class EvaluationRequest(BaseModel):
    candidate_scores: Dict[str, float]
    control_scores: Dict[str, float]
    dataset_name: str = Field(default="default-regression", max_length=255)


class PublicationRequest(BaseModel):
    destination: str = Field(default="medium", min_length=2, max_length=100)
    idempotency_key: str = Field(min_length=8, max_length=255)
    publish_status: str = Field(default="draft", pattern="^(draft|public|unlisted)$")

