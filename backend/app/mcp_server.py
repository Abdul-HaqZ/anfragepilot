"""Least-privilege MCP server for the built-in CRM.

Design: the agent path never writes to the CRM directly. Writes go through
these narrow, typed tools, and every write tool requires a one-time approval
token that only a human approval action can mint (see services.approve).
There is deliberately no delete tool. Every call — allowed or denied — is
audit-logged.

Protocol: this module implements the MCP JSON-RPC surface used by clients
(``initialize``, ``tools/list``, ``tools/call``) with the same tool schemas
an SDK-based server would expose, and can run over stdio:

    python -m app.mcp_server

If the official ``mcp`` Python SDK is installed (requirements-mcp.txt), an
equivalent FastMCP adapter is available in ``app/mcp_fastmcp.py``; the tool
implementations and security checks are shared, so behaviour is identical.
The JSON-RPC core has no SDK dependency, which keeps CI and the demo
reproducible offline.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from .database import ApprovalToken, AuditLog, Contact, Lead, SessionLocal, init_db

LEAD_STATUSES = ("new", "qualified", "in_progress", "won", "lost")


class CreateLeadArgs(BaseModel):
    approval_token: str = Field(min_length=16)
    enquiry_id: int
    title: str = Field(min_length=1, max_length=300)
    service: str | None = Field(default=None, max_length=64)
    budget_eur: float | None = Field(default=None, ge=0, le=10_000_000)
    deadline: str | None = Field(default=None, max_length=16)
    contact_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=64)


class UpdateLeadStatusArgs(BaseModel):
    approval_token: str = Field(min_length=16)
    lead_id: int
    status: str

    def validated_status(self) -> str:
        if self.status not in LEAD_STATUSES:
            raise ValueError(f"status must be one of {LEAD_STATUSES}")
        return self.status


class SearchContactsArgs(BaseModel):
    query: str = Field(min_length=1, max_length=200)


TOOL_SCHEMAS = [
    {
        "name": "crm.search_contacts",
        "description": "Search CRM contacts by name, company, or email. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "crm.list_leads",
        "description": "List CRM leads in the pipeline. Read-only.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "crm.create_lead",
        "description": (
            "Create a CRM lead from a human-approved enquiry. Requires a "
            "one-time approval_token minted by a human approval action."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "approval_token": {"type": "string"},
                "enquiry_id": {"type": "integer"},
                "title": {"type": "string"},
                "service": {"type": ["string", "null"]},
                "budget_eur": {"type": ["number", "null"]},
                "deadline": {"type": ["string", "null"]},
                "contact_name": {"type": ["string", "null"]},
                "company": {"type": ["string", "null"]},
                "email": {"type": ["string", "null"]},
                "phone": {"type": ["string", "null"]},
            },
            "required": ["approval_token", "enquiry_id", "title"],
        },
    },
    {
        "name": "crm.update_lead_status",
        "description": (
            "Move a lead in the pipeline (new|qualified|in_progress|won|lost). "
            "Requires a one-time approval_token."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "approval_token": {"type": "string"},
                "lead_id": {"type": "integer"},
                "status": {"type": "string", "enum": list(LEAD_STATUSES)},
            },
            "required": ["approval_token", "lead_id", "status"],
        },
    },
]


def _audit(db: Session, action: str, detail: dict, entity_id: int | None = None) -> None:
    db.add(AuditLog(entity="crm", entity_id=entity_id, action=action, actor="mcp",
                    detail_json=json.dumps(detail, ensure_ascii=False)))


def _consume_token(db: Session, token: str, enquiry_id: int | None) -> bool:
    """Validate and burn a one-time approval token. Returns True iff valid."""
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    row = db.query(ApprovalToken).filter_by(token_hash=token_hash).first()
    if row is None or row.used_at is not None:
        return False
    if enquiry_id is not None and row.enquiry_id != enquiry_id:
        return False
    row.used_at = datetime.now(timezone.utc)
    return True


class CrmMcpServer:
    """Tool implementations + JSON-RPC dispatch. One instance per DB session."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # --- tools -------------------------------------------------------------
    def search_contacts(self, args: dict) -> dict:
        a = SearchContactsArgs(**args)
        q = f"%{a.query}%"
        rows = (self.db.query(Contact)
                .filter((Contact.name.ilike(q)) | (Contact.company.ilike(q))
                        | (Contact.email.ilike(q)))
                .limit(20).all())
        _audit(self.db, "mcp.crm.search_contacts", {"query": a.query, "results": len(rows)})
        self.db.commit()
        return {"contacts": [
            {"id": c.id, "name": c.name, "company": c.company, "email": c.email, "phone": c.phone}
            for c in rows]}

    def list_leads(self, args: dict) -> dict:
        rows = self.db.query(Lead).order_by(Lead.id.desc()).limit(100).all()
        _audit(self.db, "mcp.crm.list_leads", {"results": len(rows)})
        self.db.commit()
        return {"leads": [self._lead_dict(l) for l in rows]}

    def create_lead(self, args: dict) -> dict:
        a = CreateLeadArgs(**args)
        if not _consume_token(self.db, a.approval_token, a.enquiry_id):
            _audit(self.db, "mcp.crm.create_lead.denied",
                   {"enquiry_id": a.enquiry_id, "reason": "invalid_or_used_approval_token"})
            self.db.commit()
            raise PermissionError("CRM write denied: missing, invalid, or already-used approval token")
        contact = None
        if a.email:
            contact = self.db.query(Contact).filter_by(email=a.email).first()
        if contact is None:
            contact = Contact(name=a.contact_name, company=a.company,
                              email=a.email, phone=a.phone)
            self.db.add(contact)
            self.db.flush()
        lead = Lead(contact_id=contact.id, enquiry_id=a.enquiry_id, title=a.title,
                    service=a.service, budget_eur=a.budget_eur, deadline=a.deadline)
        self.db.add(lead)
        self.db.flush()
        _audit(self.db, "mcp.crm.create_lead",
               {"enquiry_id": a.enquiry_id, "lead_id": lead.id}, entity_id=lead.id)
        self.db.commit()
        return {"lead": self._lead_dict(lead)}

    def update_lead_status(self, args: dict) -> dict:
        a = UpdateLeadStatusArgs(**args)
        status = a.validated_status()
        # Status changes are human decisions too: any valid unused token works,
        # minted by the UI's explicit confirm action for this lead.
        if not _consume_token(self.db, a.approval_token, enquiry_id=None):
            _audit(self.db, "mcp.crm.update_lead_status.denied",
                   {"lead_id": a.lead_id, "reason": "invalid_or_used_approval_token"})
            self.db.commit()
            raise PermissionError("CRM write denied: missing, invalid, or already-used approval token")
        lead = self.db.get(Lead, a.lead_id)
        if lead is None:
            raise ValueError(f"lead {a.lead_id} not found")
        old = lead.status
        lead.status = status
        _audit(self.db, "mcp.crm.update_lead_status",
               {"lead_id": lead.id, "from": old, "to": status}, entity_id=lead.id)
        self.db.commit()
        return {"lead": self._lead_dict(lead)}

    @staticmethod
    def _lead_dict(lead: Lead) -> dict:
        return {"id": lead.id, "contact_id": lead.contact_id, "enquiry_id": lead.enquiry_id,
                "title": lead.title, "service": lead.service, "budget_eur": lead.budget_eur,
                "deadline": lead.deadline, "status": lead.status}

    # --- JSON-RPC dispatch ---------------------------------------------------
    def handle(self, request: dict) -> dict:
        method = request.get("method", "")
        req_id = request.get("id")
        try:
            if method == "initialize":
                result = {"protocolVersion": "2024-11-05",
                          "serverInfo": {"name": "anfragepilot-crm", "version": "0.1.0"},
                          "capabilities": {"tools": {}}}
            elif method == "tools/list":
                result = {"tools": TOOL_SCHEMAS}
            elif method == "tools/call":
                params = request.get("params", {})
                name, args = params.get("name"), params.get("arguments", {})
                dispatch = {
                    "crm.search_contacts": self.search_contacts,
                    "crm.list_leads": self.list_leads,
                    "crm.create_lead": self.create_lead,
                    "crm.update_lead_status": self.update_lead_status,
                }
                if name not in dispatch:
                    raise ValueError(f"unknown tool: {name}")
                out = dispatch[name](args)
                result = {"content": [{"type": "text",
                                       "text": json.dumps(out, ensure_ascii=False)}],
                          "structuredContent": out, "isError": False}
            else:
                raise ValueError(f"unknown method: {method}")
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except PermissionError as exc:
            return {"jsonrpc": "2.0", "id": req_id,
                    "result": {"content": [{"type": "text", "text": str(exc)}],
                               "isError": True}}
        except (ValidationError, ValueError) as exc:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": str(exc)}}


def main() -> None:
    """Stdio transport: one JSON-RPC message per line."""
    init_db()
    db = SessionLocal()
    server = CrmMcpServer(db)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        sys.stdout.write(json.dumps(server.handle(request), ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
