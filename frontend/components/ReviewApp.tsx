"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AuditEntry, Enquiry, Lead, McpTool, Sample } from "@/lib/types";

const LEAD_STATUSES = ["new", "qualified", "in_progress", "won", "lost"];

function Badge({ children, tone = "slate" }: { children: React.ReactNode; tone?: string }) {
  const tones: Record<string, string> = {
    slate: "bg-slate-100 text-slate-700",
    green: "bg-emerald-100 text-emerald-800",
    amber: "bg-amber-100 text-amber-800",
    red: "bg-red-100 text-red-800",
    blue: "bg-sky-100 text-sky-800",
  };
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color = pct >= 80 ? "bg-emerald-500" : pct >= 50 ? "bg-amber-500" : "bg-red-500";
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-2 w-16 overflow-hidden rounded bg-slate-200">
        <span className={`block h-full ${color}`} style={{ width: `${pct}%` }} />
      </span>
      <span className="text-xs text-slate-500">{pct}%</span>
    </span>
  );
}

export default function ReviewApp() {
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [selected, setSelected] = useState<Enquiry | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [tools, setTools] = useState<McpTool[]>([]);
  const [intake, setIntake] = useState("");
  const [pseudonymise, setPseudonymise] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<"welcome" | "workspace">("welcome");

  useEffect(() => {
    const sync = () => {
      const hash = window.location.hash;
      if (hash === "" || hash === "#") setView("welcome");
      else setView("workspace");
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const [e, l, a] = await Promise.all([api.listEnquiries(), api.listLeads(), api.audit()]);
      setEnquiries(e);
      setLeads(l);
      setAudit(a);
      setSelected((prev) => {
        const next = prev ? e.find((x) => x.id === prev.id) ?? e[0] ?? null : e[0] ?? null;
        if (next) setDraft(next.draft_text);
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    refresh();
    api.samples().then((r) => setSamples(r.samples)).catch(() => undefined);
    api.mcpTools().then(setTools).catch(() => undefined);
  }, [refresh]);

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const ex = selected?.extraction;
  const fields: Array<[string, string | number | null, string]> = ex
    ? [
        ["Intent", ex.intent, "intent"],
        ["Service", ex.service, "service"],
        ["Budget (EUR)", ex.budget_eur, "budget_eur"],
        ["Deadline", ex.deadline, "deadline"],
        ["Urgency", ex.urgency, "urgency"],
        ["Contact", ex.contact_name, "contact_name"],
        ["Company", ex.company, "company"],
        ["Email", ex.email, "email"],
        ["Phone", ex.phone, "phone"],
        ["Register (Sie/du)", ex.register, "register"],
      ]
    : [];

  const pending = enquiries.filter((e) => e.status === "pending").length;

  if (view === "welcome") {
    return (
      <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col justify-center px-4 py-8 sm:px-8">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">AnfragePilot · live demo</p>
        <h1 className="mt-2 max-w-2xl text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
          Customer enquiries, answered carefully.
        </h1>
        <p className="mt-4 max-w-2xl text-lg text-slate-600">
          AnfragePilot reads a German customer enquiry, picks out the service,
          budget and deadline, and drafts a reply in the right register —
          Sie or du. A person approves before anything reaches the CRM.
          Nothing is sent automatically.
        </p>
        <p className="mt-3 max-w-2xl text-slate-600">
          Built for small German businesses that lose enquiries in a busy inbox.
        </p>

        <ol className="mt-8 grid gap-3 sm:grid-cols-3">
          {[
            ["1 · Read", "The enquiry is structured: intent, service, budget, deadline, contact. Missing details are named."],
            ["2 · Draft", "A reply is drafted with guardrails — no invented prices, dates or promises."],
            ["3 · Approve", "Only after human approval does a CRM lead get created, through a restricted tool layer."],
          ].map(([title, body]) => (
            <li key={title} className="rounded-xl border bg-white p-4 shadow-sm">
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-slate-600">{body}</p>
            </li>
          ))}
        </ol>

        <section aria-label="Measured results" className="mt-6 rounded-xl border bg-white p-4 shadow-sm sm:p-5">
          <h2 className="font-semibold">How well it works</h2>
          <div className="mt-3 grid gap-4 sm:grid-cols-3">
            <div><p className="text-2xl font-bold">98.1%</p><p className="text-sm text-slate-600">field accuracy on noisy enquiry text</p></div>
            <div><p className="text-2xl font-bold">1 of 1</p><p className="text-sm text-slate-600">prompt-injection attempt flagged; the draft did not comply</p></div>
            <div><p className="text-2xl font-bold">35 tests</p><p className="text-sm text-slate-600">backend tests, including approval-token misuse</p></div>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Measured on 20 synthetic German enquiries written for this project,
            including spam and the injection case. Clean text scores 100% —
            an upper bound, not a production claim.
          </p>
        </section>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <a href="#workspace" className="rounded-lg bg-slate-900 px-6 py-3 font-semibold text-white">
            Open the demo workspace
          </a>
          <a href="https://github.com/Abdul-HaqZ/anfragepilot" className="rounded-lg border border-slate-300 bg-white px-6 py-3 font-semibold">
            View the code
          </a>
        </div>
        <p className="mt-4 max-w-2xl rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900" role="note">
          Synthetic sample data only — invented people and companies. Demo
          state resets on cold starts; do not enter real enquiries.
        </p>
        <footer className="mt-10 text-xs text-slate-500">Built by Abdul Haq Zulfiqar.</footer>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-4 py-6">
      <header className="sticky top-0 z-10 -mx-4 mb-6 border-b border-slate-200 bg-slate-100/95 px-4 py-3 backdrop-blur">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <a href="#" className="text-lg font-bold tracking-tight text-slate-900">AnfragePilot</a>
          <nav aria-label="Workspace" className="flex flex-wrap gap-x-4 gap-y-1 text-sm font-medium text-slate-600">
            <a className="hover:text-slate-900" href="#intake">New enquiry</a>
            <a className="hover:text-slate-900" href="#queue">Queue</a>
            <a className="hover:text-slate-900" href="#review">Review</a>
            <a className="hover:text-slate-900" href="#crm">CRM &amp; audit</a>
            <a className="hover:text-slate-900" href="#">Overview</a>
          </nav>
          <p className="ml-auto text-sm text-slate-500">
            {enquiries.length} enquiries · {pending} pending · {leads.length} CRM leads
          </p>
        </div>
      </header>
      <p className="mb-6 max-w-3xl rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900" role="note">
        Live demo — synthetic sample data only. State resets on cold
        starts/redeploys; do not enter real enquiries. Nothing is sent
        automatically.
      </p>

      {error && (
        <div className="mb-4 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <section id="intake" className="mb-6 grid scroll-mt-24 gap-4 [&>*]:min-w-0 rounded-xl border bg-white p-4 shadow-sm lg:grid-cols-2">
        <div>
          <h2 className="mb-2 font-semibold">New enquiry</h2>
          <textarea
            className="h-36 w-full rounded border p-2 text-sm"
            placeholder="Paste a German customer enquiry…"
            value={intake}
            onChange={(e) => setIntake(e.target.value)}
          />
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <button
              className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              disabled={busy || !intake.trim()}
              onClick={() =>
                run(async () => {
                  const created = await api.createEnquiry(intake, pseudonymise);
                  setIntake("");
                  setSelected(created);
                  setDraft(created.draft_text);
                })
              }
            >
              Extract + draft reply
            </button>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={pseudonymise}
                onChange={(e) => setPseudonymise(e.target.checked)}
              />
              Pseudonymise PII before storing
            </label>
          </div>
        </div>
        <div>
          <h2 className="mb-2 font-semibold">Synthetic samples</h2>
          <div className="flex max-h-40 flex-wrap gap-2 overflow-y-auto">
            {samples.map((s) => (
              <button
                key={s.id}
                className="rounded border px-2 py-1 text-xs hover:bg-slate-50"
                onClick={() => setIntake(s.text)}
              >
                {s.id}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Includes Sie/du register, budget ranges, relative deadlines, spam, and a
            prompt-injection attempt (anfrage-10).
          </p>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-3 [&>*]:min-w-0">
        <section id="queue" className="scroll-mt-24 rounded-xl border bg-white p-4 shadow-sm">
          <h2 className="mb-3 font-semibold">Enquiry queue ({enquiries.length})</h2>
          <ul className="space-y-2">
            {enquiries.map((e) => (
              <li key={e.id}>
                <button
                  className={`w-full rounded border p-2 text-left text-sm hover:bg-slate-50 ${
                    selected?.id === e.id ? "border-slate-900 bg-slate-50" : ""
                  }`}
                  onClick={() => {
                    setSelected(e);
                    setDraft(e.draft_text);
                  }}
                >
                  <span className="flex flex-wrap items-center gap-2">
                    <strong>#{e.id}</strong>
                    <Badge tone={e.status === "approved" ? "green" : e.status === "rejected" ? "red" : "amber"}>
                      {e.status}
                    </Badge>
                    <Badge tone="blue">{e.intent}</Badge>
                    <Badge>{e.register}</Badge>
                    {e.injection_detected && <Badge tone="red">injection flagged</Badge>}
                  </span>
                  <span className="mt-1 block truncate text-slate-600">
                    {e.extraction.company ?? e.extraction.contact_name ?? e.source_text.slice(0, 60)}
                  </span>
                </button>
              </li>
            ))}
            {enquiries.length === 0 && (
              <li className="text-sm text-slate-500">
                No enquiries yet — paste one or load a synthetic sample.
              </li>
            )}
          </ul>
        </section>

        <section id="review" className="scroll-mt-24 rounded-xl border bg-white p-4 shadow-sm lg:col-span-2">
          {selected && ex ? (
            <>
              <h2 className="mb-3 font-semibold">
                Review enquiry #{selected.id}{" "}
                <Badge tone={selected.status === "approved" ? "green" : selected.status === "rejected" ? "red" : "amber"}>
                  {selected.status}
                </Badge>
                {selected.injection_detected && (
                  <span className="ml-2">
                    <Badge tone="red">prompt injection flagged — treated as data only</Badge>
                  </span>
                )}
              </h2>
              <div className="grid gap-4 md:grid-cols-2 [&>*]:min-w-0">
                <div>
                  <h3 className="mb-1 text-sm font-medium text-slate-700">Source enquiry</h3>
                  <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap rounded bg-slate-50 p-3 text-sm">
                    {selected.source_text}
                  </pre>
                  <h3 className="mb-1 mt-4 text-sm font-medium text-slate-700">Extraction</h3>
                  <table className="w-full text-sm">
                    <tbody>
                      {fields.map(([label, value, key]) => (
                        <tr key={key} className="border-b last:border-0">
                          <td className="py-1 pr-2 text-slate-500">{label}</td>
                          <td className="py-1 pr-2 font-medium">{value ?? "—"}</td>
                          <td className="py-1">
                            {ex.confidence[key] !== undefined && (
                              <ConfidenceBar value={ex.confidence[key]} />
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {ex.missing_info.length > 0 && (
                    <p className="mt-2 text-sm">
                      Missing info:{" "}
                      {ex.missing_info.map((m) => (
                        <span key={m} className="mr-1">
                          <Badge tone="amber">{m}</Badge>
                        </span>
                      ))}
                    </p>
                  )}
                </div>
                <div>
                  <h3 className="mb-1 text-sm font-medium text-slate-700">
                    Reply draft (editable, never auto-sent)
                  </h3>
                  <textarea
                    className="h-64 w-full rounded border p-2 text-sm"
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    disabled={selected.status !== "pending"}
                  />
                  {selected.guardrail_violations.length > 0 ? (
                    <p className="mt-1 text-sm text-red-700">
                      Guardrail violations: {selected.guardrail_violations.join(", ")}
                    </p>
                  ) : (
                    <p className="mt-1 text-sm text-emerald-700">
                      Guardrail passed: no invented prices, dates, or promises.
                    </p>
                  )}
                  {selected.status === "pending" && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        className="rounded border px-3 py-2 text-sm disabled:opacity-50"
                        disabled={busy}
                        onClick={() =>
                          run(() => api.updateEnquiry(selected.id, { draft_text: draft }))
                        }
                      >
                        Save draft edit
                      </button>
                      <button
                        className="rounded bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                        disabled={busy}
                        onClick={() => run(() => api.approveEnquiry(selected.id))}
                      >
                        Approve and create CRM lead
                      </button>
                      <button
                        className="rounded bg-red-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                        disabled={busy}
                        onClick={() => run(() => api.rejectEnquiry(selected.id))}
                      >
                        Reject
                      </button>
                    </div>
                  )}
                  {selected.lead_id && (
                    <p className="mt-2 text-sm text-slate-600">
                      CRM lead #{selected.lead_id} created after human approval.
                    </p>
                  )}
                </div>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-500">Select an enquiry to review.</p>
          )}
        </section>
      </div>

      <div id="crm" className="mt-6 grid scroll-mt-24 gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <section className="rounded-xl border bg-white p-4 shadow-sm">
          <h2 className="mb-3 font-semibold">CRM pipeline ({leads.length} leads)</h2>
          {leads.length === 0 ? (
            <p className="text-sm text-slate-500">
              No leads yet. Leads appear only after a human approves an enquiry.
            </p>
          ) : (
            <ul className="space-y-2">
              {leads.map((lead) => (
                <li key={lead.id} className="flex flex-wrap items-center gap-2 rounded border p-2 text-sm">
                  <strong>#{lead.id}</strong>
                  <span>{lead.title}</span>
                  {lead.budget_eur !== null && <Badge tone="blue">{lead.budget_eur} EUR</Badge>}
                  {lead.deadline && <Badge>by {lead.deadline}</Badge>}
                  <select
                    className="ml-auto rounded border px-2 py-1 text-sm"
                    value={lead.status}
                    onChange={(e) => run(() => api.updateLeadStatus(lead.id, e.target.value))}
                  >
                    {LEAD_STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </li>
              ))}
            </ul>
          )}
          <h3 className="mb-2 mt-5 font-semibold">MCP tools (least privilege)</h3>
          <ul className="space-y-1 text-sm text-slate-600">
            {tools.map((t) => (
              <li key={t.name}>
                <code className="rounded bg-slate-100 px-1">{t.name}</code> — {t.description}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-slate-500">
            Write tools require a one-time approval token minted by a human approval.
            There is no delete tool.
          </p>
        </section>

        <section className="rounded-xl border bg-white p-4 shadow-sm">
          <h2 className="mb-3 font-semibold">Audit log</h2>
          <ul className="max-h-96 space-y-1 overflow-y-auto text-sm">
            {audit.map((a) => (
              <li key={a.id} className="flex flex-wrap gap-2 border-b py-1 last:border-0">
                <Badge tone={a.actor === "human" ? "green" : a.actor === "mcp" ? "blue" : "slate"}>
                  {a.actor}
                </Badge>
                <code className="text-xs">{a.action}</code>
                <span className="text-xs text-slate-500">
                  {a.entity}#{a.entity_id ?? "—"}
                </span>
              </li>
            ))}
            {audit.length === 0 && <li className="text-slate-500">No actions yet.</li>}
          </ul>
        </section>
      </div>
    </main>
  );
}
