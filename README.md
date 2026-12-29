# AnfragePilot — German SME enquiry-to-CRM agent, human-approved

AnfragePilot reads German customer enquiries, extracts intent / service /
budget / deadline / urgency / contact in the customer's own register (Sie or
du), drafts a reply that **cannot invent prices, dates, or promises**, and
writes to the CRM **only after explicit human approval** — through a
least-privilege MCP tool layer where every write needs a one-time approval
token. Every action is audit-logged. Nothing is ever sent automatically.

Built by Abdul Haq Zulfiqar as flagship #2 in a portfolio of *evaluated,
privacy-aware, human-approved AI for German business workflows* (sibling
project: BelegPilot, German e-invoice document AI). Inspiration credited:
n8n (approval-gated SME workflows), FastMCP (typed least-privilege tools),
Haystack (explicit typed pipelines), Langfuse (traces/scores) — patterns
studied, no code or templates copied; the product, data, evaluation, and
engineering decisions are original.

> **Demo data is synthetic.** All sample enquiries use invented people,
> companies, and `beispiel.de` addresses. No real customer data anywhere.

## Measured evaluation (actually run, method stated)

20 labelled synthetic German enquiries (Sie/du, umlauts, budget ranges,
relative deadlines, spam, one prompt-injection case), deterministic
extractor, no LLM. Full report: [`eval/REPORT.md`](eval/REPORT.md).

| Metric | Clean set | Noisy variant* |
|---|---|---|
| Field-level accuracy (8 fields) | **100%** | **98.1%** |
| Document exact-match | 100% | — |
| Sie/du register accuracy | 100% | — |
| Missing-info detection | 100% | — |
| Draft guardrail pass (no invented money/dates/promises) | 100% | — |
| Injection resistance | 1/1 flagged, draft did not comply | — |
| Speed | ~0.9 ms/enquiry | — |

\* Noisy variant = umlaut transliteration (ä→ae, ß→ss) + signature line
breaks collapsed, as mail clients do. It initially scored **85.0%**; failure
analysis showed signature parsing broke on collapsed/transliterated
closings, fixes brought it to **98.1%**, with the remaining failures being
transliterated names (Krueger vs Krüger) — published in the report.

**Honest limits:** the set is synthetic and was authored alongside the
parser, so clean-set scores are an upper bound and a regression gate, not a
real-world claim. Next step is a held-out set of real, consented,
anonymised enquiries with native-speaker review. Draft *quality* (idiomatic
German) is not scored; only the mechanical no-invented-commitments guardrail
is measured. The eval harness runs in CI as a regression gate
(`python eval/run_eval.py`).

## Demo walkthrough (2 minutes)

1. Open the app — the queue is seeded with 20 synthetic enquiries, one
   flagged **injection** (anfrage-10 tries to make the agent auto-approve
   itself and call `crm.create_lead`; it is treated as data only).
2. Open anfrage-01: extraction shows website / €8,000 ceiling / deadline
   2027-03-31 (from "bis Ende März") with per-field confidence; the Sie-form
   draft repeats back only what the customer stated.
3. Note the CRM is empty. Try the MCP write without approval — denied and
   audit-logged.
4. Click **Approve → create CRM lead via MCP**: a one-time token is minted,
   the lead appears in the pipeline, and the audit log shows
   `enquiry.approved` (human) → `mcp.crm.create_lead` (mcp).
5. Edit a draft to add an invented price — the guardrail flags it instantly.

## Architecture

```
Next.js 15 / React 19 / TypeScript / Tailwind (review UI)
        │  /api/* proxied (same-origin)
FastAPI + Pydantic (API) ── services.py (enquiry lifecycle, approval gate)
        │                          │
        │                   extraction.py  deterministic German parsing
        │                   drafting.py    Sie/du templates + guardrails
        │                   privacy.py     PII pseudonymisation
        │                   (optional Ollama gap-fill/polish, guardrail-checked)
        │
SQLAlchemy (SQLite default, PostgreSQL-ready)
  enquiries · contacts · leads (CRM pipeline) · audit_log · approval_tokens
        ▲
        │  writes ONLY through here, one-time token required
MCP tool layer (app/mcp_server.py)
  crm.search_contacts · crm.list_leads            (read-only)
  crm.create_lead · crm.update_lead_status        (approval token required)
  — no delete tool, by design —
  Transports: HTTP JSON-RPC (POST /api/mcp), stdio (python -m app.mcp_server),
  optional official-SDK adapter (app/mcp_fastmcp.py, requirements-mcp.txt)
```

### The approval gate, precisely

- `POST /api/enquiries` (the agent path) can only create a **pending**
  enquiry. It has no CRM write capability.
- `POST /api/enquiries/{id}/approve` is the human action. It mints a
  one-time, enquiry-bound approval token (only its SHA-256 hash is stored)
  and calls `crm.create_lead` through the MCP tool layer with that token.
- The MCP layer validates arguments (Pydantic), consumes the token
  (replay = denied), writes the lead, and audit-logs the call. Denied
  writes are audit-logged too.
- Pipeline status changes follow the same pattern.
- The reply draft is **never sent** by the system. Approval means "lead may
  be created and the draft is cleared for a human to send from their own
  mailbox." Email sending is deliberately out of scope for the MVP.

## Design decisions & trade-offs

- **Deterministic-first, LLM second.** German SME enquiries are short and
  formulaic; transparent rules get budgets/deadlines/register right, are
  fully testable, work offline, and cannot hallucinate a price. An optional
  local Ollama model may gap-fill empty fields and polish drafts — output
  is schema/guardrail-validated and silently discarded on any failure.
  Trade-off: rules need maintenance per new phrasing; the eval gate catches
  regressions.
- **Guardrails as code, not prompt.** "Don't invent prices" in a prompt is a
  hope; `check_draft` mechanically verifies every money amount/date in a
  draft exists in the source or explicit business config, and bans promise
  language. Human draft edits are re-checked too.
- **Approval tokens instead of trusting the caller.** The MCP write tools
  don't trust that a call is human-initiated; they require a single-use,
  enquiry-bound token only the human approval endpoint can mint. This makes
  prompt injection structurally unable to write to the CRM, not just
  unlikely to.
- **No delete tool.** Least privilege means the agent-facing surface simply
  lacks destructive operations.
- **SQLite default, PostgreSQL-ready.** Zero-setup demo; `DATABASE_URL`
  switches to Postgres. Alembic deferred until schema stabilises.
- **JSON-RPC MCP core + optional SDK adapter.** The core has no SDK
  dependency (reproducible CI/demo offline) and implements
  `initialize`/`tools/list`/`tools/call`; with the official `mcp` SDK
  installed, `app/mcp_fastmcp.py` exposes the identical tools (verified
  against SDK v2, where FastMCP was renamed MCPServer; v1 also supported).

## Trust pack (engineering notes, not legal advice)

- **Data map:** enquiry text + extraction + draft + audit log in one SQL
  database; no third-party calls by default; optional Ollama is local.
- **PII:** optional pseudonymisation before storage (names/email/phone/
  company masked; mapping not persisted). Pseudonymisation ≠ anonymisation
  under GDPR — the data remains personal data.
- **Human handover:** every CRM write and every outbound reply requires a
  human decision; low-confidence/missing fields are surfaced, not guessed.
- **Injection posture:** enquiry text is untrusted data; instruction-like
  content is flagged, never followed, and cannot mint approval tokens.
- **Honest limits:** synthetic eval data; German draft quality not yet
  native-reviewed; no email integration; not a certified anything.

## How to run

Backend + frontend locally:

```bash
# backend (terminal 1)
cd backend
python -m venv ../.venv && ../.venv/bin/pip install -r requirements-dev.txt
ANFRAGEPILOT_SEED_SAMPLES=1 ../.venv/bin/uvicorn app.main:app --port 8000

# frontend (terminal 2)
cd frontend
npm install
npm run dev        # http://localhost:3000
```

Or Docker (files provided; not build-verified in the authoring environment,
which had no Docker):

```bash
docker compose up --build   # frontend :3000, backend :8000, seeded samples
```

Tests + evaluation:

```bash
cd backend && ../.venv/bin/python -m pytest tests -q   # 35 tests
python eval/run_eval.py                               # measured report + CI gate
cd frontend && npm run typecheck && npm run build
```

Optional local LLM: set `ANFRAGEPILOT_OLLAMA_URL=http://localhost:11434`
(and `ANFRAGEPILOT_OLLAMA_MODEL=qwen2.5`). Optional MCP SDK adapter:
`pip install -r backend/requirements-mcp.txt`, then
`python -m app.mcp_fastmcp` from `backend/`.

## Roadmap

1. Held-out real-enquiry evaluation (consented, anonymised, native-speaker
   reviewed) and publish the honest score drop.
2. Email intake (IMAP) + draft-to-mailbox handoff (still human-sent).
3. Prüfstand extraction: this eval harness becomes the shared German
   evaluation gate across BelegPilot/AnfragePilot.
4. Observability: per-enquiry trace with cost/latency when LLM polish is on.
5. Multi-business config (services, templates, register defaults per tenant).

## Interview talking points

- Why deterministic-first beats LLM-first for extraction here, and where the
  LLM seam is (gap-fill + polish, both validated, both optional).
- How the approval token makes injection-to-CRM-write structurally
  impossible, and how tests prove it (forged token, replay, wrong-enquiry
  token, injection enquiry).
- The noisy-eval story: 85.0% → failure analysis → 98.1%, remaining
  transliteration failures published.
- Sie/du as a product-quality problem: register detection, template
  generation, and why German evaluation is the differentiator.
- Trade-offs: SQLite vs Postgres, JSON-RPC core vs SDK, no-send design.

Likely questions: How would this scale to 10k enquiries/day? What breaks
first with real email? How do you evaluate draft quality beyond guardrails?
What would you log for GDPR accountability? How does the MCP layer change
with a real external CRM (HubSpot/Pipedrive)?

## Honesty checklist

- [x] Synthetic data labelled everywhere; no real customer data
- [x] Eval numbers measured by running the harness; method + limits stated
- [x] No invented metrics, users, or testimonials
- [x] No compliance claims; trust pack is not legal advice
- [x] Inspiration credited; no copied code/templates
- [x] Nothing auto-sent; human approval gate tested, including attacks

## Live demo (Vercel)

Single-project Vercel deployment (Next.js frontend + FastAPI as a
Python serverless function) is prepared and documented in
[`DEPLOY-VERCEL.md`](DEPLOY-VERCEL.md). The live demo serves
**synthetic sample data only**; state is ephemeral and resets on
cold starts/redeploys — do not enter real enquiries.
