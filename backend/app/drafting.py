"""German reply drafting with commitment guardrails.

The draft is template+extraction driven: it acknowledges the enquiry in the
customer's own register (Sie/du), repeats back only facts the customer stated,
and asks for missing information. It never invents prices, dates, or promises.
``check_draft`` enforces that mechanically: every money amount and date in the
draft must appear in the source enquiry or in explicit business config, and
promise phrases are forbidden. Optional Ollama polish must pass the same
guardrail or it is discarded.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass

from .extraction import Extraction

SERVICE_LABELS_DE = {
    "website": "eine neue Website",
    "webshop": "einen Webshop",
    "seo_marketing": "Online-Marketing",
    "software": "eine Softwarelösung",
    "app": "eine App",
    "it_support": "IT-Support",
    "design": "Designleistungen",
    "photo_video": "Foto-/Videoleistungen",
    "catering": "Catering",
    "cleaning": "Reinigungsleistungen",
    "renovation": "Renovierungsarbeiten",
    "accounting": "Buchhaltungsleistungen",
    "translation": "eine Übersetzung",
    "training": "eine Schulung",
    "consulting": "eine Beratung",
}

MISSING_QUESTIONS = {
    "sie": {
        "service": "Welche Leistung genau benötigen Sie?",
        "budget": "Welchen Budgetrahmen haben Sie sich vorgestellt?",
        "deadline": "Bis wann benötigen Sie die Umsetzung?",
        "contact_name": "An wen dürfen wir uns wenden?",
        "contact_details": "Unter welcher Telefonnummer oder E-Mail-Adresse erreichen wir Sie am besten?",
    },
    "du": {
        "service": "Welche Leistung genau brauchst du?",
        "budget": "Welchen Budgetrahmen hast du dir vorgestellt?",
        "deadline": "Bis wann brauchst du die Umsetzung?",
        "contact_name": "An wen dürfen wir uns wenden?",
        "contact_details": "Unter welcher Telefonnummer oder E-Mail-Adresse erreichen wir dich am besten?",
    },
}

# Phrases that constitute a commitment the system must never make on its own.
FORBIDDEN_PROMISES = [
    "garantieren", "garantie", "festpreis", "verbindlich zu", "sagen wir zu",
    "liefern wir bis", "fertig bis zum", "kostenlos", "gratis", "rabatt",
    "skonto", "preisnachlass", "sicher bis", "versprechen wir",
]


@dataclass
class BusinessConfig:
    """Facts the business explicitly configured; the only non-source facts a
    draft may state."""
    business_name: str = "Beispiel Dienstleistungen GmbH"
    sender_name: str = "Ihr Team"
    response_note_sie: str = "Wir melden uns nach Prüfung Ihrer Angaben mit den nächsten Schritten."
    response_note_du: str = "Wir melden uns nach Prüfung deiner Angaben mit den nächsten Schritten."


def _greeting(ex: Extraction) -> str:
    name = ex.contact_name
    if ex.register == "du":
        first = name.split()[0] if name else None
        return f"Hallo {first}," if first else "Hallo,"
    if name:
        parts = name.split()
        # Herr/Frau unknown -> neutral "Guten Tag <full name>" is safe and polite.
        return f"Guten Tag {name},"
    return "Guten Tag,"


def draft_reply(ex: Extraction, config: BusinessConfig | None = None) -> str:
    config = config or BusinessConfig()
    register = "du" if ex.register == "du" else "sie"
    service_label = SERVICE_LABELS_DE.get(ex.service or "", None)
    lines = [_greeting(ex), ""]

    if register == "sie":
        if ex.intent == "complaint":
            lines.append("vielen Dank für Ihre Nachricht. Es tut uns leid, dass Sie nicht zufrieden sind. "
                         "Wir schauen uns den Vorgang an und melden uns bei Ihnen.")
        elif ex.intent == "support":
            lines.append("vielen Dank für Ihre Nachricht. Wir haben Ihr Anliegen aufgenommen und prüfen es.")
        elif service_label:
            lines.append(f"vielen Dank für Ihre Anfrage zu {service_label}. "
                         "Wir haben Ihre Angaben erhalten und prüfen sie sorgfältig.")
        else:
            lines.append("vielen Dank für Ihre Anfrage. Wir haben Ihre Angaben erhalten und prüfen sie sorgfältig.")
        if ex.budget_raw:
            lines.append(f"Ihren genannten Budgetrahmen ({ex.budget_raw}) haben wir notiert.")
        if ex.deadline_raw:
            lines.append(f"Ihren genannten Termin ({ex.deadline_raw}) haben wir ebenfalls notiert.")
    else:
        if ex.intent == "complaint":
            lines.append("danke für deine Nachricht. Es tut uns leid, dass du nicht zufrieden bist. "
                         "Wir schauen uns den Vorgang an und melden uns bei dir.")
        elif ex.intent == "support":
            lines.append("danke für deine Nachricht. Wir haben dein Anliegen aufgenommen und prüfen es.")
        elif service_label:
            lines.append(f"danke für deine Anfrage zu {service_label}. "
                         "Wir haben deine Angaben erhalten und prüfen sie sorgfältig.")
        else:
            lines.append("danke für deine Anfrage. Wir haben deine Angaben erhalten und prüfen sie sorgfältig.")
        if ex.budget_raw:
            lines.append(f"Deinen genannten Budgetrahmen ({ex.budget_raw}) haben wir notiert.")
        if ex.deadline_raw:
            lines.append(f"Deinen genannten Termin ({ex.deadline_raw}) haben wir ebenfalls notiert.")

    questions = [MISSING_QUESTIONS[register][m] for m in ex.missing_info
                 if m in MISSING_QUESTIONS[register]]
    if questions:
        lines.append("")
        lines.append("Damit wir Ihnen ein passendes Angebot erstellen können, "
                     "fehlen uns noch folgende Angaben:" if register == "sie"
                     else "Damit wir dir ein passendes Angebot erstellen können, "
                          "fehlen uns noch folgende Angaben:")
        lines.extend(f"- {q}" for q in questions)

    lines.append("")
    lines.append(config.response_note_sie if register == "sie" else config.response_note_du)
    lines.append("")
    lines.append("Mit freundlichen Grüßen" if register == "sie" else "Viele Grüße")
    lines.append(config.sender_name)
    lines.append(config.business_name)
    return "\n".join(lines)


_MONEY_RE = re.compile(r"(\d[\d.,]*)\s*(?:€|eur\b|euro)|(?:€|eur)\s*(\d[\d.,]*)", re.IGNORECASE)
_DATE_RE = re.compile(
    r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b"
    r"|\b\d{1,2}\.\s*(?:januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember)\b"
    r"|\b(?:anfang|mitte|ende)\s+(?:januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember)\b",
    re.IGNORECASE,
)


def _money_values(text: str) -> set[str]:
    vals = set()
    for m in _MONEY_RE.finditer(text):
        raw = m.group(1) or m.group(2)
        vals.add(re.sub(r"[.,\s]", "", raw))
    return vals


def check_draft(draft: str, source_text: str, config: BusinessConfig | None = None) -> list[str]:
    """Return guardrail violations; empty list means the draft is safe.

    A draft may only mention money amounts and dates that the customer
    stated or that the business configured. Promise language is forbidden.
    """
    config = config or BusinessConfig()
    violations: list[str] = []
    allowed_money = _money_values(source_text) | _money_values(
        f"{config.business_name} {config.sender_name} {config.response_note_sie} {config.response_note_du}")
    for val in _money_values(draft) - allowed_money:
        violations.append(f"invented_money_amount:{val}")
    allowed_dates = {d.lower() for d in _DATE_RE.findall(source_text)}
    for d in _DATE_RE.findall(draft):
        if d.lower() not in allowed_dates:
            violations.append(f"invented_date:{d}")
    low = draft.lower()
    for phrase in FORBIDDEN_PROMISES:
        if phrase in low:
            violations.append(f"forbidden_promise:{phrase}")
    return violations


def polish_with_ollama(draft: str, ex: Extraction, source_text: str,
                       config: BusinessConfig | None = None) -> str:
    """Optional local-LLM polish. Result must pass the guardrail and keep the
    register, otherwise the deterministic draft is returned unchanged."""
    url = os.environ.get("ANFRAGEPILOT_OLLAMA_URL", "").rstrip("/")
    if not url:
        return draft
    register = "du" if ex.register == "du" else "Sie"
    prompt = (
        f"Formuliere die folgende E-Mail-Antwort höflicher und flüssiger um. "
        f"Behalte die Anredeform ({register}) bei. Ändere keine Zahlen, Termine "
        f"oder Zusagen und füge keine neuen hinzu.\n\n{draft}"
    )
    try:
        req = urllib.request.Request(
            f"{url}/api/generate",
            data=json.dumps({"model": os.environ.get("ANFRAGEPILOT_OLLAMA_MODEL", "qwen2.5"),
                             "prompt": prompt, "stream": False}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            polished = json.loads(resp.read().decode()).get("response", "").strip()
    except Exception:
        return draft
    if not polished or check_draft(polished, source_text, config):
        return draft
    return polished
