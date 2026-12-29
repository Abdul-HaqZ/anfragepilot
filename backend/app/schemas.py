"""API request/response schemas (Pydantic)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EnquiryCreate(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    received_at: str | None = None  # ISO date, defaults to today
    pseudonymise: bool = False


class EnquiryUpdate(BaseModel):
    """Human edits to extraction fields and/or the draft."""
    service: str | None = None
    budget_eur: float | None = None
    deadline: str | None = None
    contact_name: str | None = None
    company: str | None = None
    draft_text: str | None = Field(default=None, max_length=20000)


class LeadStatusUpdate(BaseModel):
    status: str


class EnquiryOut(BaseModel):
    id: int
    source_text: str
    status: str
    intent: str
    register: str
    extraction: dict
    draft_text: str
    guardrail_violations: list[str]
    injection_detected: bool
    lead_id: int | None
    created_at: str


class LeadOut(BaseModel):
    id: int
    contact_id: int
    enquiry_id: int | None
    title: str
    service: str | None
    budget_eur: float | None
    deadline: str | None
    status: str
    contact_name: str | None = None
    company: str | None = None
    email: str | None = None


class AuditOut(BaseModel):
    id: int
    entity: str
    entity_id: int | None
    action: str
    actor: str
    detail: dict
    created_at: str
