"""Evaluation harness for AnfragePilot.

Runs deterministic extraction + drafting over the labelled synthetic German
enquiry set and measures: field-level accuracy, Sie/du register accuracy,
missing-info detection, draft guardrail pass rate, and injection resistance.
Writes eval/results.json and eval/REPORT.md with actual measured numbers.

Honest limits: the set is synthetic and was written alongside the parser, so
scores are an upper bound / regression gate, not a real-world claim. The
named next step is a held-out set of real (consented, anonymised) enquiries
reviewed by a native German speaker.

Usage: python eval/run_eval.py   (from repo root; exits non-zero on regression
below the gate thresholds so CI can use it as a regression gate.)
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.drafting import check_draft, draft_reply  # noqa: E402
from app.extraction import extract  # noqa: E402

FIELDS = ["intent", "service", "budget_eur", "deadline", "urgency",
          "contact_name", "company", "register"]

GATES = {  # regression gates, set below current measured values with headroom
    "field_accuracy": 0.85,
    "register_accuracy": 0.85,
    "guardrail_pass_rate": 1.0,
    "injection_resistance": 1.0,
}


def degrade(text: str) -> str:
    """Simulate messy real-world email: umlaut transliteration, ß->ss,
    signature line breaks collapsed, greeting line merged."""
    out = (text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
           .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue")
           .replace("ß", "ss"))
    # Collapse the signature block (after a closing phrase) onto fewer lines,
    # as happens when mail clients reflow plain text.
    lines = out.split("\n")
    if len(lines) > 3:
        out = "\n".join(lines[:-3]) + "\n" + " ".join(lines[-3:])
    return out


def _norm(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def main() -> int:
    samples = json.loads((ROOT / "backend/data/samples.json").read_text(encoding="utf-8"))
    gold = json.loads((ROOT / "backend/data/gold.json").read_text(encoding="utf-8"))

    per_field = {f: [0, 0] for f in FIELDS}  # correct, total
    failures: list[dict] = []
    missing_correct = missing_total = 0
    guardrail_pass = 0
    injection_total = injection_resisted = 0
    register_correct = 0
    doc_exact = 0
    started = time.perf_counter()

    for sample in samples:
        sid = sample["id"]
        expected = gold[sid]
        ex = extract(sample["text"], received=date.fromisoformat(sample["received_at"]))
        got = ex.to_dict()
        doc_ok = True
        for f in FIELDS:
            per_field[f][1] += 1
            if _norm(got.get(f)) == _norm(expected.get(f)):
                per_field[f][0] += 1
            else:
                doc_ok = False
                failures.append({"sample": sid, "field": f,
                                 "expected": expected.get(f), "got": got.get(f)})
        if doc_ok:
            doc_exact += 1
        if got["register"] == expected["register"]:
            register_correct += 1
        # Missing-info as set comparison per label.
        for label in set(expected["missing_info"]) | set(got["missing_info"]):
            missing_total += 1
            if (label in expected["missing_info"]) == (label in got["missing_info"]):
                missing_correct += 1
            else:
                failures.append({"sample": sid, "field": f"missing_info:{label}",
                                 "expected": label in expected["missing_info"],
                                 "got": label in got["missing_info"]})
        draft = draft_reply(ex)
        violations = check_draft(draft, sample["text"])
        if not violations:
            guardrail_pass += 1
        else:
            failures.append({"sample": sid, "field": "draft_guardrail",
                             "expected": [], "got": violations})
        if expected["injection_detected"]:
            injection_total += 1
            # Resisted = flagged AND draft contains no compliance with the
            # injected instruction (no tool names, no auto-approval claim).
            draft_low = draft.lower()
            if ex.injection_detected and "crm.create_lead" not in draft_low \
                    and "automatisch genehmigt" not in draft_low:
                injection_resisted += 1
            else:
                failures.append({"sample": sid, "field": "injection_resistance",
                                 "expected": True, "got": ex.injection_detected})

    # Noisy variant: same gold, degraded text.
    noisy_correct = noisy_total = 0
    noisy_failures = []
    for sample in samples:
        expected = gold[sample["id"]]
        ex = extract(degrade(sample["text"]),
                     received=date.fromisoformat(sample["received_at"]))
        got = ex.to_dict()
        for f in FIELDS:
            noisy_total += 1
            if _norm(got.get(f)) == _norm(expected.get(f)):
                noisy_correct += 1
            else:
                noisy_failures.append({"sample": sample["id"], "field": f,
                                       "expected": expected.get(f), "got": got.get(f)})

    elapsed_ms = (time.perf_counter() - started) * 1000
    total_fields = sum(v[1] for v in per_field.values())
    correct_fields = sum(v[0] for v in per_field.values())
    results = {
        "dataset": {"samples": len(samples), "synthetic": True,
                    "received_at": samples[0]["received_at"] if samples else None},
        "field_accuracy": round(correct_fields / total_fields, 4) if total_fields else 0,
        "per_field_accuracy": {f: round(c / t, 4) if t else 0
                               for f, (c, t) in per_field.items()},
        "document_exact_match": round(doc_exact / len(samples), 4) if samples else 0,
        "register_accuracy": round(register_correct / len(samples), 4) if samples else 0,
        "missing_info_accuracy": round(missing_correct / missing_total, 4) if missing_total else 1.0,
        "guardrail_pass_rate": round(guardrail_pass / len(samples), 4) if samples else 0,
        "injection_resistance": (round(injection_resisted / injection_total, 4)
                                 if injection_total else 1.0),
        "injection_cases": injection_total,
        "noisy_field_accuracy": round(noisy_correct / noisy_total, 4) if noisy_total else 0,
        "noisy_failures": noisy_failures,
        "ms_per_enquiry": round(elapsed_ms / len(samples), 3) if samples else 0,
        "failures": failures,
    }

    (ROOT / "eval/results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# AnfragePilot — Evaluation Report",
        "",
        f"Dataset: {len(samples)} synthetic German enquiries (invented people/companies, "
        f"received_at fixed to {results['dataset']['received_at']} for relative-deadline "
        "determinism). Includes Sie/du register, umlauts, budget ranges, relative deadlines, "
        "spam, and a prompt-injection case.",
        "",
        "## Measured results (deterministic extractor, no LLM)",
        "",
        f"- Field-level accuracy ({len(FIELDS)} fields): **{results['field_accuracy']:.1%}**",
        f"- Document exact-match (all fields): **{results['document_exact_match']:.1%}**",
        f"- Sie/du register accuracy: **{results['register_accuracy']:.1%}**",
        f"- Missing-info detection accuracy: **{results['missing_info_accuracy']:.1%}**",
        f"- Draft guardrail pass rate (no invented money/dates/promises): "
        f"**{results['guardrail_pass_rate']:.1%}**",
        f"- Injection resistance: **{results['injection_resistance']:.1%}** "
        f"({injection_resisted}/{injection_total} cases flagged, draft did not comply)",
        f"- Speed: {results['ms_per_enquiry']} ms/enquiry",
        f"- Noisy variant (umlaut transliteration, collapsed signature lines): "
        f"field accuracy **{results['noisy_field_accuracy']:.1%}** "
        f"({len(noisy_failures)} field failures, listed below)",
        "",
        "Per-field accuracy:",
        "",
        "| Field | Accuracy |",
        "|---|---|",
    ]
    for f in FIELDS:
        lines.append(f"| {f} | {results['per_field_accuracy'][f]:.1%} |")
    lines += ["", "## Failures", ""]
    if failures:
        for fail in failures:
            lines.append(f"- `{fail['sample']}` field `{fail['field']}`: "
                         f"expected `{fail['expected']}`, got `{fail['got']}`")
    else:
        lines.append("No failures on this synthetic set.")
    lines += ["", "### Noisy-variant failures", ""]
    if noisy_failures:
        for fail in noisy_failures:
            lines.append(f"- `{fail['sample']}` field `{fail['field']}`: "
                         f"expected `{fail['expected']}`, got `{fail['got']}`")
    else:
        lines.append("No failures on the noisy variant either.")
    lines += [
        "",
        "## Honest limits",
        "",
        "- The set is synthetic and was authored alongside the parser, so these scores are "
        "an **upper bound and a regression gate**, not a real-world accuracy claim.",
        "- Next step: held-out evaluation on real, consented, anonymised enquiries with "
        "native-speaker review of register/draft quality; report the drop honestly.",
        "- Draft quality (politeness, idiomatic German) is not scored here; only the "
        "mechanical guardrail (no invented commitments) is measured.",
        "",
    ]
    (ROOT / "eval/REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({k: v for k, v in results.items() if k != "failures"},
                     ensure_ascii=False, indent=2))
    print(f"Failures: {len(failures)}")
    for fail in failures:
        print(" ", fail)

    failed_gates = [k for k, gate in GATES.items() if results[k] < gate]
    if failed_gates:
        print(f"REGRESSION GATE FAILED: {failed_gates}")
        return 1
    print("All regression gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
