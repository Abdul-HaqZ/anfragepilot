"""Application services: enquiry lifecycle and the human-approval gate.

The agent path (extraction + drafting) can only create a *pending* enquiry.
The CRM write happens exclusively in ``approve_enquiry``, which is a human
action: it mints a one-time approval token and calls the MCP tool layer
(crm.create_lead) with it. Nothing is ever sent by email in this MVP; the
approved draft is stored for the human to send through their own mailbox.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from .database import ApprovalToken, AuditLog, Contact, Enquiry, Lead
from .drafting import BusinessConfig, check_draft, draft_reply, polish_with_ollama
from .extraction import OllamaExtractor, extract
from .mcp_server import CrmMcpServer
from .privacy import pseudonymise

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _audit(db: Session, entity: str, entity_id: int | None, action: str,
           actor: str, detail: dict) -> None:
    db.add(AuditLog(entity=entity, entity_id=entity_id, action=action, actor=actor,
                    detail_json=json.dumps(detail, ensure_ascii=False)))


def load_samples() -> list[dict]:
    path = DATA_DIR / "samples.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def create_enquiry(db: Session, text: str, received: date | None = None,
                   pseudonymise_text: bool = False) -> Enquiry:
    received = received or date.today()
    ex = extract(text, received=received)
    ex = OllamaExtractor().gap_fill(text, ex)
    config = BusinessConfig()
    draft = polish_with_ollama(draft_reply(ex, config), ex, text, config)
    violations = check_draft(draft, text, config)

    stored_text = text
    if pseudonymise_text:
        stored_text, _mapping = pseudonymise(text, ex.contact_name, ex.company)

    enquiry = Enquiry(
        source_text=stored_text,
        status="pending",
        intent=ex.intent,
        register=ex.register,
        extraction_json=json.dumps(ex.to_dict(), ensure_ascii=False),
        draft_text=draft,
        guardrail_violations_json=json.dumps(violations),
        injection_detected=ex.injection_detected,
    )
    db.add(enquiry)
    db.flush()
    _audit(db, "enquiry", enquiry.id, "enquiry.created", "agent",
           {"intent": ex.intent, "register": ex.register,
            "injection_detected": ex.injection_detected,
            "guardrail_violations": violations,
            "pseudonymised": pseudonymise_text})
    if ex.injection_detected:
        _audit(db, "enquiry", enquiry.id, "enquiry.injection_flagged", "system",
               {"note": "Enquiry text contained instruction-like content; treated as data only."})
    db.commit()
    db.refresh(enquiry)
    return enquiry


def seed_samples(db: Session) -> int:
    """Load synthetic samples as pending enquiries (idempotent-ish: only when empty)."""
    if db.query(Enquiry).count() > 0:
        return 0
    count = 0
    for sample in load_samples():
        received = date.fromisoformat(sample["received_at"])
        create_enquiry(db, sample["text"], received=received)
        count += 1
    return count


def update_enquiry(db: Session, enquiry: Enquiry, changes: dict) -> Enquiry:
    """Human edits. Draft edits are re-checked against the guardrail."""
    if enquiry.status != "pending":
        raise ValueError("Only pending enquiries can be edited")
    extraction = json.loads(enquiry.extraction_json)
    edited = {}
    for field_name in ("service", "budget_eur", "deadline", "contact_name", "company"):
        if changes.get(field_name) is not None:
            edited[field_name] = {"from": extraction.get(field_name), "to": changes[field_name]}
            extraction[field_name] = changes[field_name]
    enquiry.extraction_json = json.dumps(extraction, ensure_ascii=False)
    if changes.get("draft_text") is not None:
        enquiry.draft_text = changes["draft_text"]
        edited["draft_text"] = {"changed": True}
    violations = check_draft(enquiry.draft_text, enquiry.source_text, BusinessConfig())
    enquiry.guardrail_violations_json = json.dumps(violations)
    _audit(db, "enquiry", enquiry.id, "enquiry.edited", "human",
           {"changes": edited, "guardrail_violations": violations})
    db.commit()
    db.refresh(enquiry)
    return enquiry


def _mint_token(db: Session, enquiry_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(ApprovalToken(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        enquiry_id=enquiry_id))
    db.commit()
    return token


def approve_enquiry(db: Session, enquiry: Enquiry) -> Enquiry:
    """Human approval: the ONLY path that writes to the CRM.

    Mints a one-time token and calls crm.create_lead through the MCP tool
    layer. The reply draft is NOT sent anywhere; approval means "lead may be
    created and draft is cleared for the human to send".
    """
    if enquiry.status != "pending":
        raise ValueError(f"Enquiry already decided: {enquiry.status}")
    extraction = json.loads(enquiry.extraction_json)
    token = _mint_token(db, enquiry.id)
    _audit(db, "enquiry", enquiry.id, "enquiry.approved", "human",
           {"note": "Human approved; CRM write via MCP tool with one-time token."})
    db.commit()

    service = extraction.get("service")
    title = f"Anfrage: {service or extraction.get('intent', 'other')}"
    if extraction.get("company"):
        title += f" — {extraction['company']}"
    elif extraction.get("contact_name"):
        title += f" — {extraction['contact_name']}"

    server = CrmMcpServer(db)
    result = server.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "crm.create_lead", "arguments": {
            "approval_token": token,
            "enquiry_id": enquiry.id,
            "title": title,
            "service": service,
            "budget_eur": extraction.get("budget_eur"),
            "deadline": extraction.get("deadline"),
            "contact_name": extraction.get("contact_name"),
            "company": extraction.get("company"),
            "email": extraction.get("email"),
            "phone": extraction.get("phone"),
        }},
    })
    payload = result.get("result", {})
    if payload.get("isError"):
        raise PermissionError(payload["content"][0]["text"])
    lead = payload["structuredContent"]["lead"]
    enquiry.status = "approved"
    enquiry.lead_id = lead["id"]
    enquiry.decided_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def reject_enquiry(db: Session, enquiry: Enquiry) -> Enquiry:
    if enquiry.status != "pending":
        raise ValueError(f"Enquiry already decided: {enquiry.status}")
    enquiry.status = "rejected"
    enquiry.decided_at = datetime.now(timezone.utc)
    _audit(db, "enquiry", enquiry.id, "enquiry.rejected", "human", {})
    db.commit()
    db.refresh(enquiry)
    return enquiry


def update_lead_status(db: Session, lead: Lead, status: str) -> Lead:
    """Human pipeline move, also through the MCP tool layer with a token."""
    token = _mint_token(db, enquiry_id=lead.enquiry_id or 0)
    _audit(db, "lead", lead.id, "lead.status_change_requested", "human",
           {"to": status})
    db.commit()
    server = CrmMcpServer(db)
    result = server.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "crm.update_lead_status", "arguments": {
            "approval_token": token, "lead_id": lead.id, "status": status}},
    })
    payload = result.get("result", {})
    if payload.get("isError"):
        raise PermissionError(payload["content"][0]["text"])
    if "error" in result:
        raise ValueError(result["error"]["message"])
    db.refresh(lead)
    return lead


def enquiry_to_dict(e: Enquiry) -> dict:
    return {
        "id": e.id, "source_text": e.source_text, "status": e.status,
        "intent": e.intent, "register": e.register,
        "extraction": json.loads(e.extraction_json),
        "draft_text": e.draft_text,
        "guardrail_violations": json.loads(e.guardrail_violations_json),
        "injection_detected": e.injection_detected,
        "lead_id": e.lead_id,
        "created_at": e.created_at.isoformat() if e.created_at else "",
    }


def lead_to_dict(db: Session, lead: Lead) -> dict:
    contact = db.get(Contact, lead.contact_id)
    return {
        "id": lead.id, "contact_id": lead.contact_id, "enquiry_id": lead.enquiry_id,
        "title": lead.title, "service": lead.service, "budget_eur": lead.budget_eur,
        "deadline": lead.deadline, "status": lead.status,
        "contact_name": contact.name if contact else None,
        "company": contact.company if contact else None,
        "email": contact.email if contact else None,
    }
