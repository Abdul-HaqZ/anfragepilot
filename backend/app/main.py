"""AnfragePilot API.

Human-approval invariant: POST /api/enquiries only creates a pending enquiry
(extraction + draft). The CRM write happens exclusively via
POST /api/enquiries/{id}/approve, a human action that mints a one-time token
for the MCP tool layer. POST /api/mcp exposes the MCP JSON-RPC surface so the
approval gate can be inspected (and attacked in tests) directly.
"""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database import AuditLog, Enquiry, Lead, SessionLocal, init_db
from .mcp_server import TOOL_SCHEMAS, CrmMcpServer
from .schemas import EnquiryCreate, EnquiryUpdate, LeadStatusUpdate
from . import services


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_default = "1" if os.environ.get("VERCEL") else "0"
    if os.environ.get("ANFRAGEPILOT_SEED_SAMPLES", seed_default) == "1":
        db = SessionLocal()
        try:
            services.seed_samples(db)
        finally:
            db.close()
    yield


app = FastAPI(title="AnfragePilot", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "anfragepilot"}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": services.load_samples(),
            "note": "Synthetic demo enquiries; invented people and companies."}


@app.post("/api/enquiries", status_code=201)
def create_enquiry(payload: EnquiryCreate, db: Session = Depends(get_db)) -> dict:
    received = date.fromisoformat(payload.received_at) if payload.received_at else None
    enquiry = services.create_enquiry(db, payload.text, received=received,
                                      pseudonymise_text=payload.pseudonymise)
    return services.enquiry_to_dict(enquiry)


@app.get("/api/enquiries")
def list_enquiries(status: str | None = None, db: Session = Depends(get_db)) -> dict:
    q = db.query(Enquiry).order_by(Enquiry.id.desc())
    if status:
        q = q.filter_by(status=status)
    return {"enquiries": [services.enquiry_to_dict(e) for e in q.limit(200).all()]}


@app.get("/api/enquiries/{enquiry_id}")
def get_enquiry(enquiry_id: int, db: Session = Depends(get_db)) -> dict:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found")
    return services.enquiry_to_dict(enquiry)


@app.patch("/api/enquiries/{enquiry_id}")
def update_enquiry(enquiry_id: int, payload: EnquiryUpdate,
                   db: Session = Depends(get_db)) -> dict:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found")
    try:
        enquiry = services.update_enquiry(db, enquiry, payload.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return services.enquiry_to_dict(enquiry)


@app.post("/api/enquiries/{enquiry_id}/approve")
def approve_enquiry(enquiry_id: int, db: Session = Depends(get_db)) -> dict:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found")
    try:
        enquiry = services.approve_enquiry(db, enquiry)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    return services.enquiry_to_dict(enquiry)


@app.post("/api/enquiries/{enquiry_id}/reject")
def reject_enquiry(enquiry_id: int, db: Session = Depends(get_db)) -> dict:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found")
    try:
        enquiry = services.reject_enquiry(db, enquiry)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return services.enquiry_to_dict(enquiry)


@app.get("/api/leads")
def list_leads(db: Session = Depends(get_db)) -> dict:
    leads = db.query(Lead).order_by(Lead.id.desc()).limit(200).all()
    return {"leads": [services.lead_to_dict(db, lead) for lead in leads]}


@app.post("/api/leads/{lead_id}/status")
def update_lead_status(lead_id: int, payload: LeadStatusUpdate,
                       db: Session = Depends(get_db)) -> dict:
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(404, "Lead not found")
    try:
        lead = services.update_lead_status(db, lead, payload.status)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    return services.lead_to_dict(db, lead)


@app.get("/api/audit")
def audit_log(limit: int = 100, db: Session = Depends(get_db)) -> dict:
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500)).all()
    return {"audit": [{
        "id": r.id, "entity": r.entity, "entity_id": r.entity_id,
        "action": r.action, "actor": r.actor,
        "detail": json.loads(r.detail_json or "{}"),
        "created_at": r.created_at.isoformat() if r.created_at else "",
    } for r in rows]}


@app.get("/api/mcp/tools")
def mcp_tools() -> dict:
    return {"tools": TOOL_SCHEMAS}


@app.post("/api/mcp")
async def mcp_jsonrpc(request: Request, db: Session = Depends(get_db)) -> dict:
    """MCP JSON-RPC surface. Write tools require a human-minted approval token."""
    payload = await request.json()
    return CrmMcpServer(db).handle(payload)
