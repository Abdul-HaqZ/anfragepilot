"""PII pseudonymisation for enquiry text.

Pseudonymisation is not anonymisation under GDPR: the mapping exists, so the
data stays personal data. It still reduces exposure in logs, demos, and any
optional external model call. The mapping is returned to the caller and is
never persisted by this module.
"""

from __future__ import annotations

import re


def pseudonymise(text: str, contact_name: str | None = None,
                 company: str | None = None) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    out = text

    def sub(pattern: str, placeholder: str, s: str) -> str:
        def repl(m: re.Match) -> str:
            mapping.setdefault(placeholder, m.group(0))
            return placeholder
        return re.sub(pattern, repl, s)

    out = sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[E-MAIL]", out)
    out = sub(r"(?:\+49|0)[\s\-/]?\d[\d\s\-/]{5,}\d", "[TELEFON]", out)
    if contact_name:
        for part in contact_name.split():
            if len(part) > 2:
                mapping.setdefault("[NAME]", contact_name)
                out = re.sub(rf"\b{re.escape(part)}\b", "[NAME]", out)
    if company:
        mapping.setdefault("[FIRMA]", company)
        out = out.replace(company, "[FIRMA]")
    return out, mapping
