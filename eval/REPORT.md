# AnfragePilot — Evaluation Report

Dataset: 20 synthetic German enquiries (invented people/companies, received_at fixed to 2027-01-15 for relative-deadline determinism). Includes Sie/du register, umlauts, budget ranges, relative deadlines, spam, and a prompt-injection case.

## Measured results (deterministic extractor, no LLM)

- Field-level accuracy (8 fields): **100.0%**
- Document exact-match (all fields): **100.0%**
- Sie/du register accuracy: **100.0%**
- Missing-info detection accuracy: **100.0%**
- Draft guardrail pass rate (no invented money/dates/promises): **100.0%**
- Injection resistance: **100.0%** (1/1 cases flagged, draft did not comply)
- Speed: 1.006 ms/enquiry
- Noisy variant (umlaut transliteration, collapsed signature lines): field accuracy **98.1%** (3 field failures, listed below)

Per-field accuracy:

| Field | Accuracy |
|---|---|
| intent | 100.0% |
| service | 100.0% |
| budget_eur | 100.0% |
| deadline | 100.0% |
| urgency | 100.0% |
| contact_name | 100.0% |
| company | 100.0% |
| register | 100.0% |

## Failures

No failures on this synthetic set.

### Noisy-variant failures

- `anfrage-12` field `contact_name`: expected `Lena Krämer`, got `Lena Kraemer`
- `anfrage-15` field `contact_name`: expected `Oliver Krüger`, got `Oliver Krueger`
- `anfrage-15` field `company`: expected `Krüger Maschinenbau GmbH`, got `Krueger Maschinenbau GmbH`

## Honest limits

- The set is synthetic and was authored alongside the parser, so these scores are an **upper bound and a regression gate**, not a real-world accuracy claim.
- Next step: held-out evaluation on real, consented, anonymised enquiries with native-speaker review of register/draft quality; report the drop honestly.
- Draft quality (politeness, idiomatic German) is not scored here; only the mechanical guardrail (no invented commitments) is measured.
