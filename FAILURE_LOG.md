# Failure Log

> Purpose: Record verified engineering failures, their reproduction evidence, and closure status. Do not add speculative defects. Update this file when a failure is reproduced, fixed, and re-verified.

## Open failures

### SCAN-FL-001 — Extracted-text size-limit error message does not satisfy its test contract
- **Severity:** Medium
- **Status:** Open
- **Detected:** 2026-12-16
- **Workflow:** CI — [run #49767295917](https://github.com/Gitcoder12/Scan-Slash/actions/runs/49767295917)
- **Branch / commit:** `unified` / `c0230c4c78a5fb8fae2340c8059b932b35858310`
- **Failing job / step:** `tests (3.10)`, `tests (3.11)`, `tests (3.12)`, `tests (3.13)` / `Run tests`
- **Failing test:** `test_rejects_extracted_text_over_limit`
- **Observed mismatch:** The test expects the error text to match `character limit`, while the implementation raises `Extracted text from 'paper.txt' exceeds the 16-character processing limit.`
- **Location:** `tests/test_documents.py:57`; implementation in the document loader's extracted-text limit path.
- **Likely cause:** The user-facing error wording changed without updating the test contract, or vice versa.
- **Next action:** Decide the intended stable message contract. Prefer wording that clearly includes “character limit”, then update the implementation or test consistently. Do not weaken the size-limit behavior itself.
- **Verification required:** Run the focused test and the complete Python test matrix for Python 3.10–3.13.

## Closure record
| ID | Fixed by | Fix commit / PR | Verification run | Closed date |
|---|---|---|---|---|
| SCAN-FL-001 | — | — | — | — |
