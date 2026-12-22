"""
Pydantic v2 request/response schemas for the FastAPI layer.

All API inputs and outputs are validated through these.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# --- Email Schemas ---

class EmailSummary(BaseModel):
    """Lightweight email record for list endpoints."""
    id: int
    sender: str
    subject: str
    category: Optional[str]
    criticality_score: Optional[int]
    is_critical: bool
    status: str
    received_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class EmailDetail(EmailSummary):
    """Full email record including entities and reply."""
    entities: Optional[dict] = None
    reply: Optional["ReplySummary"] = None

    model_config = {"from_attributes": True}


# --- Reply Schemas ---

class ReplySummary(BaseModel):
    id: int
    email_id: int
    ai_draft_subject: Optional[str]
    ai_draft_body: Optional[str]
    final_subject: Optional[str]
    final_body: Optional[str]
    status: str
    sent_at: Optional[datetime]
    approved_by: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Approval Schemas ---

class ApproveRequest(BaseModel):
    """Request to approve the AI draft reply."""
    approved_by: str = Field(default="owner", description="Identifier of the approver")


class EditRequest(BaseModel):
    """Request to send an edited reply."""
    subject: str = Field(..., description="Modified reply subject")
    body: str = Field(..., description="Modified reply body")
    approved_by: str = Field(default="owner")


class RejectRequest(BaseModel):
    """Request to reject a reply."""
    reason: str = Field(default="", description="Reason for rejection")
    rejected_by: str = Field(default="owner")


class ApprovalResponse(BaseModel):
    success: bool
    email_id: int
    new_status: str
    message: str


# --- FTE Schemas ---

class FteSnapshot(BaseModel):
    """FTE savings for a single log entry."""
    id: int
    date: datetime
    emails_processed: int
    minutes_saved: float
    fte_saved: float
    cost_saved_usd: float

    model_config = {"from_attributes": True}


class FteSummary(BaseModel):
    """Cumulative FTE totals for dashboard."""
    total_emails_processed: int
    total_minutes_saved: float
    total_fte_saved: float
    total_cost_saved_usd: float
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None


# Resolve forward reference
EmailDetail.model_rebuild()
