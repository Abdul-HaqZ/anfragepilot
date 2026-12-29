"""Optional FastMCP adapter over the same CRM tools.

Install the official MCP SDK (requirements-mcp.txt) and run:

    python -m app.mcp_fastmcp

The tool implementations, approval-token checks, and audit logging are shared
with app.mcp_server, so the security behaviour is identical whichever
transport a client uses. If the SDK is not installed this module explains
itself instead of failing obscurely; the JSON-RPC core in app.mcp_server
works without it.
"""

from __future__ import annotations

from .database import SessionLocal, init_db
from .mcp_server import CrmMcpServer


def build_server():
    try:
        try:
            from mcp.server.fastmcp import FastMCP as _Server  # SDK v1
        except ImportError:
            from mcp.server.mcpserver import MCPServer as _Server  # SDK v2
    except ImportError as exc:  # pragma: no cover - depends on optional SDK
        raise SystemExit(
            "The 'mcp' SDK is not installed. Install requirements-mcp.txt, or "
            "use the dependency-free JSON-RPC server: python -m app.mcp_server"
        ) from exc

    init_db()
    tools = CrmMcpServer(SessionLocal())
    mcp = _Server("anfragepilot-crm")

    @mcp.tool()
    def crm_search_contacts(query: str) -> dict:
        """Search CRM contacts by name, company, or email. Read-only."""
        return tools.search_contacts({"query": query})

    @mcp.tool()
    def crm_list_leads() -> dict:
        """List CRM leads in the pipeline. Read-only."""
        return tools.list_leads({})

    @mcp.tool()
    def crm_create_lead(approval_token: str, enquiry_id: int, title: str,
                        service: str | None = None, budget_eur: float | None = None,
                        deadline: str | None = None, contact_name: str | None = None,
                        company: str | None = None, email: str | None = None,
                        phone: str | None = None) -> dict:
        """Create a CRM lead. Requires a one-time human approval token."""
        return tools.create_lead({
            "approval_token": approval_token, "enquiry_id": enquiry_id, "title": title,
            "service": service, "budget_eur": budget_eur, "deadline": deadline,
            "contact_name": contact_name, "company": company, "email": email,
            "phone": phone,
        })

    @mcp.tool()
    def crm_update_lead_status(approval_token: str, lead_id: int, status: str) -> dict:
        """Move a lead in the pipeline. Requires a one-time human approval token."""
        return tools.update_lead_status({
            "approval_token": approval_token, "lead_id": lead_id, "status": status})

    return mcp


if __name__ == "__main__":
    build_server().run()
