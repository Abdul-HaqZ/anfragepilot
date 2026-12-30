"use client";

// English is the starting language. German is one click away, top right,
// and the choice is remembered. Sample enquiries and reply drafts stay
// German in both modes — that is the customer content, labelled as such.

import { useCallback, useEffect, useState } from "react";

export type Lang = "en" | "de";
const KEY = "anfragepilot-lang";

export function useLang() {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem(KEY);
    if (saved === "de" || saved === "en") setLangState(saved);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    window.localStorage.setItem(KEY, next);
  }, []);
  return { lang, setLang, t: STRINGS[lang] };
}

export function LangSwitcher({ lang, setLang }: { lang: Lang; setLang: (l: Lang) => void }) {
  return (
    <div className="inline-flex overflow-hidden rounded-lg border border-slate-300 bg-white text-sm font-semibold" role="group" aria-label="Language / Sprache">
      {(["en", "de"] as Lang[]).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={lang === l}
          onClick={() => setLang(l)}
          className={`px-3 py-1.5 uppercase ${lang === l ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}

const en = {
  liveDemo: "AnfragePilot · live demo",
  headline: "Customer enquiries, answered carefully.",
  intro: "AnfragePilot reads a German customer enquiry, picks out the service, budget and deadline, and drafts a reply in the right register — Sie or du. A person approves before anything reaches the CRM. Nothing is sent automatically.",
  audience: "Built for small German businesses that lose enquiries in a busy inbox.",
  steps: [
    ["1 · Read", "The enquiry is structured: intent, service, budget, deadline, contact. Missing details are named."],
    ["2 · Draft", "A reply is drafted with guardrails — no invented prices, dates or promises."],
    ["3 · Approve", "Only after human approval does a CRM lead get created, through a restricted tool layer."],
  ] as [string, string][],
  resultsLabel: "Measured results",
  resultsTitle: "How well it works",
  metric1: "field accuracy on noisy enquiry text",
  metric2value: "1 of 1",
  metric2: "prompt-injection attempt flagged; the draft did not comply",
  metric3value: "35 tests",
  metric3: "backend tests, including approval-token misuse",
  basis: "Measured on 20 synthetic German enquiries written for this project, including spam and the injection case. Clean text scores 100% — an upper bound, not a production claim.",
  openWorkspace: "Open the demo workspace",
  viewCode: "View the code",
  syntheticNote: "Synthetic sample data only — invented people and companies. Demo state resets on cold starts; do not enter real enquiries.",
  builtBy: "Built by Abdul Haq Zulfiqar.",
  sampleContentNote: "Sample enquiries and reply drafts are German in both languages — that is the customer content being handled.",
  workspaceLabel: "Workspace",
  navNew: "New enquiry",
  navQueue: "Queue",
  navReview: "Review",
  navCrm: "CRM & audit",
  navOverview: "Overview",
  counts: (total: number, pending: number, leads: number) =>
    `${total} enquiries · ${pending} pending · ${leads} CRM leads`,
  workspaceNote: "Live demo — synthetic sample data only. State resets on cold starts/redeploys; do not enter real enquiries. Nothing is sent automatically.",
  pastePlaceholder: "Paste a German customer enquiry…",
  extractDraft: "Extract + draft reply",
  pseudonymise: "Pseudonymise PII before storing",
  samplesTitle: "Synthetic samples (German)",
  samplesNote: "Includes Sie/du register, budget ranges, relative deadlines, spam, and a prompt-injection attempt (anfrage-10).",
  queueTitle: (n: number) => `Enquiry queue (${n})`,
  injectionFlagged: "injection flagged",
  noEnquiries: "No enquiries yet — paste one or load a synthetic sample.",
  reviewTitle: (id: number) => `Review enquiry #${id}`,
  injectionDataOnly: "prompt injection flagged — treated as data only",
  sourceEnquiry: "Source enquiry (German)",
  extraction: "Extraction",
  missingInfo: "Missing info:",
  draftTitle: "Reply draft (German, editable, never auto-sent)",
  guardrailViolations: "Guardrail violations:",
  guardrailPassed: "Guardrail passed: no invented prices, dates, or promises.",
  saveDraft: "Save draft edit",
  approveLead: "Approve and create CRM lead",
  reject: "Reject",
  leadCreated: (id: number) => `CRM lead #${id} created after human approval.`,
  selectEnquiry: "Select an enquiry to review.",
  crmTitle: (n: number) => `CRM pipeline (${n} leads)`,
  noLeads: "No leads yet. Leads appear only after a human approves an enquiry.",
  by: "by",
  mcpTitle: "MCP tools (least privilege)",
  mcpNote: "Write tools require a one-time approval token minted by a human approval. There is no delete tool.",
  auditLog: "Audit log",
  noActions: "No actions yet.",
  fields: {
    intent: "Intent", service: "Service", budget: "Budget (EUR)", deadline: "Deadline",
    urgency: "Urgency", contact: "Contact", company: "Company", email: "Email",
    phone: "Phone", register: "Register (Sie/du)",
  },
  status: { pending: "pending", approved: "approved", rejected: "rejected" } as Record<string, string>,
  leadStatus: { new: "new", qualified: "qualified", in_progress: "in progress", won: "won", lost: "lost" } as Record<string, string>,
  value: (v: string) => v,
  missing: (v: string) => v,
  violation: (v: string) => v,
  toolDesc: (name: string, desc: string) => desc,
  actor: (v: string) => v,
};

const de: typeof en = {
  liveDemo: "AnfragePilot · Live-Demo",
  headline: "Kundenanfragen, sorgfältig beantwortet.",
  intro: "AnfragePilot liest eine deutsche Kundenanfrage, erkennt Leistung, Budget und Frist und entwirft eine Antwort in der richtigen Anrede — Sie oder du. Ein Mensch gibt frei, bevor etwas ins CRM kommt. Nichts wird automatisch gesendet.",
  audience: "Für kleine deutsche Betriebe, die Anfragen im vollen Postfach verlieren.",
  steps: [
    ["1 · Lesen", "Die Anfrage wird strukturiert: Absicht, Leistung, Budget, Frist, Kontakt. Fehlende Angaben werden benannt."],
    ["2 · Entwerfen", "Eine Antwort wird mit Leitplanken entworfen — keine erfundenen Preise, Termine oder Zusagen."],
    ["3 · Freigeben", "Erst nach menschlicher Freigabe entsteht ein CRM-Lead, über eine eingeschränkte Werkzeugschicht."],
  ],
  resultsLabel: "Gemessene Ergebnisse",
  resultsTitle: "Wie gut es funktioniert",
  metric1: "Feldgenauigkeit bei verrauschtem Anfragetext",
  metric2value: "1 von 1",
  metric2: "Prompt-Injection-Versuch erkannt; der Entwurf hat nicht mitgemacht",
  metric3value: "35 Tests",
  metric3: "Backend-Tests, inklusive Missbrauch des Freigabe-Tokens",
  basis: "Gemessen an 20 synthetischen deutschen Anfragen, die für dieses Projekt geschrieben wurden, inklusive Spam und dem Injection-Fall. Sauberer Text erreicht 100 % — eine Obergrenze, keine Produktionsbehauptung.",
  openWorkspace: "Demo-Arbeitsbereich öffnen",
  viewCode: "Code ansehen",
  syntheticNote: "Nur synthetische Beispieldaten — erfundene Personen und Firmen. Der Demo-Zustand wird bei Kaltstarts zurückgesetzt; keine echten Anfragen eingeben.",
  builtBy: "Gebaut von Abdul Haq Zulfiqar.",
  sampleContentNote: "Beispielanfragen und Antwortentwürfe sind in beiden Sprachen deutsch — das ist der bearbeitete Kundeninhalt.",
  workspaceLabel: "Arbeitsbereich",
  navNew: "Neue Anfrage",
  navQueue: "Warteschlange",
  navReview: "Prüfung",
  navCrm: "CRM & Protokoll",
  navOverview: "Übersicht",
  counts: (total, pending, leads) =>
    `${total} Anfragen · ${pending} offen · ${leads} CRM-Leads`,
  workspaceNote: "Live-Demo — nur synthetische Beispieldaten. Zustand wird bei Kaltstarts/Neubereitstellungen zurückgesetzt; keine echten Anfragen eingeben. Nichts wird automatisch gesendet.",
  pastePlaceholder: "Deutsche Kundenanfrage einfügen…",
  extractDraft: "Extrahieren + Antwort entwerfen",
  pseudonymise: "Personendaten vor dem Speichern pseudonymisieren",
  samplesTitle: "Synthetische Beispiele (deutsch)",
  samplesNote: "Enthält Sie-/du-Anrede, Budgetspannen, relative Fristen, Spam und einen Prompt-Injection-Versuch (anfrage-10).",
  queueTitle: (n) => `Anfragen-Warteschlange (${n})`,
  injectionFlagged: "Injection erkannt",
  noEnquiries: "Noch keine Anfragen — eine einfügen oder ein synthetisches Beispiel laden.",
  reviewTitle: (id) => `Anfrage #${id} prüfen`,
  injectionDataOnly: "Prompt-Injection erkannt — nur als Daten behandelt",
  sourceEnquiry: "Originalanfrage (deutsch)",
  extraction: "Extraktion",
  missingInfo: "Fehlende Angaben:",
  draftTitle: "Antwortentwurf (deutsch, bearbeitbar, nie automatisch gesendet)",
  guardrailViolations: "Leitplanken-Verstöße:",
  guardrailPassed: "Leitplanken bestanden: keine erfundenen Preise, Termine oder Zusagen.",
  saveDraft: "Entwurf speichern",
  approveLead: "Freigeben und CRM-Lead erstellen",
  reject: "Ablehnen",
  leadCreated: (id) => `CRM-Lead #${id} nach menschlicher Freigabe erstellt.`,
  selectEnquiry: "Anfrage auswählen, um sie zu prüfen.",
  crmTitle: (n) => `CRM-Pipeline (${n} Leads)`,
  noLeads: "Noch keine Leads. Leads entstehen nur nach menschlicher Freigabe einer Anfrage.",
  by: "bis",
  mcpTitle: "MCP-Werkzeuge (geringste Rechte)",
  mcpNote: "Schreibwerkzeuge brauchen ein einmaliges Freigabe-Token aus einer menschlichen Freigabe. Es gibt kein Löschwerkzeug.",
  auditLog: "Prüfprotokoll",
  noActions: "Noch keine Aktionen.",
  fields: {
    intent: "Absicht", service: "Leistung", budget: "Budget (EUR)", deadline: "Frist",
    urgency: "Dringlichkeit", contact: "Kontakt", company: "Firma", email: "E-Mail",
    phone: "Telefon", register: "Anrede (Sie/du)",
  },
  status: { pending: "offen", approved: "freigegeben", rejected: "abgelehnt" },
  leadStatus: { new: "neu", qualified: "qualifiziert", in_progress: "in Arbeit", won: "gewonnen", lost: "verloren" },
  value: (v) => ({
    quote_request: "Angebotsanfrage", booking: "Buchung", support: "Support", complaint: "Beschwerde",
    spam: "Spam", other: "Sonstiges", information: "Information", partnership: "Partnerschaft",
    low: "niedrig", normal: "normal", medium: "mittel", high: "hoch", urgent: "dringend",
    website: "Website", webshop: "Webshop", seo_marketing: "SEO/Marketing", software: "Software",
    app: "App", it_support: "IT-Support", design: "Design", photo_video: "Foto/Video",
    catering: "Catering", cleaning: "Reinigung", renovation: "Renovierung",
    accounting: "Buchhaltung", translation: "Übersetzung", training: "Schulung", consulting: "Beratung",
  } as Record<string, string>)[v] ?? v,
  missing: (v) => ({
    budget: "Budget", deadline: "Frist", contact_name: "Kontaktname", company: "Firma",
    email: "E-Mail", phone: "Telefon", service: "Leistung", location: "Ort", contact_details: "Kontaktdaten",
  } as Record<string, string>)[v] ?? v,
  violation: (v) => v
    .replace("invented_money_amount:", "erfundener Betrag: ")
    .replace("invented_date:", "erfundenes Datum: ")
    .replace("forbidden_promise:", "verbotene Zusage: "),
  toolDesc: (name, desc) => ({
    "crm.search_contacts": "CRM-Kontakte nach Name, Firma oder E-Mail suchen. Nur lesen.",
    "crm.list_leads": "CRM-Leads in der Pipeline auflisten. Nur lesen.",
    "crm.create_lead": "CRM-Lead erstellen. Braucht ein einmaliges menschliches Freigabe-Token.",
    "crm.update_lead_status": "Lead-Status ändern. Braucht ein einmaliges menschliches Freigabe-Token.",
  } as Record<string, string>)[name] ?? desc,
  actor: (v) => ({ human: "Mensch", system: "System", mcp: "MCP" } as Record<string, string>)[v] ?? v,
};

export const STRINGS = { en, de };
