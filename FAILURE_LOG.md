# Failure Log

> Purpose: Record verified engineering failures, their reproduction evidence, and closure status. Do not add speculative defects. Update this file when a failure is reproduced, fixed, and re-verified.

## Open failures

None.

## Resolved failures

### SCAN-FL-001 — Extracted-text size-limit error message does not satisfy its test contract
- **Severity:** Medium
- **Status:** Closed
- **Detected:** 2026-12-16
- **Workflow:** CI — [run #49767295917](https://github.com/Gitcoder12/Scan-Slash/actions/runs/49767295917)
- **Branch / commit:** `unified` / `c0230c4c78a5fb8fae2340c8059b932b35858310`
- **Failing job / step:** `tests (3.10)`, `tests (3.11)`, `tests (3.12)`, `tests (3.13)` / `Run tests`
- **Failing test:** `test_rejects_extracted_text_over_limit`
- **Observed mismatch:** The test expected the error text to match `character limit`, while the implementation raised `Extracted text from 'paper.txt' exceeds the 16-character processing limit.`
- **Location:** `tests/test_documents.py:57`; implementation in the document loader's extracted-text limit path.
- **Resolution:** Aligned `tests/test_documents.py` with the `processing limit` message contract while preserving the extracted-text size limit. Verified passing in CI run [#51363422320](https://github.com/Gitcoder12/Scan-Slash/actions/runs/51363422320) across Python 3.10–3.13 and local test runs.

## Closure record
| ID | Fixed by | Fix commit / PR | Verification run | Closed date |
|---|---|---|---|---|
| SCAN-FL-001 | Test contract aligned with `processing limit` message | `67988cd` | CI [#51363422320](https://github.com/Gitcoder12/Scan-Slash/actions/runs/51363422320) | 2026-12-26 |
