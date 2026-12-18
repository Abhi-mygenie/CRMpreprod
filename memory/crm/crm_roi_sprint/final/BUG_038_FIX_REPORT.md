# BUG-038 — Fix Report

**Date**: 2026-11-02
**Role**: Bug Fix Agent
**Risk**: LOW (2-line variable name correction, no logic change)

## Reproduction
`customers.py:471` — `phone_match.get("pos_customer_id")` calls `.get()` on the imported **function** `phone_match` (from `core.phone`), not on the found document `phone_match_doc` (line 462).
`customers.py:474` — `existing = phone_match` assigns the function as the "existing customer."

Both lines are inside a `try/except` block (lines 555-569). The `AttributeError` is silently caught → record counted as **failed** → existing customer **not updated** → `duplicates_merged` counter mislabeled.

**Confirmed**: `type(phone_match)` = `<class 'function'>`, `hasattr(phone_match, 'get')` = `False`.

## Root Cause
**CODE_ERROR** — variable name typo. Likely introduced when CR-100 renamed the local variable from `phone_match` to `phone_match_doc` to avoid shadowing the imported function name. The logger line (471) and assignment (474) were not updated.

## Fix
| Line | Before | After |
|---|---|---|
| 471 | `phone_match.get("pos_customer_id"),` | `phone_match_doc.get("pos_customer_id"),  # BUG-038 fix` |
| 474 | `existing = phone_match` | `existing = phone_match_doc  # BUG-038 fix` |

## Files Changed
- `routers/customers.py` — 2 lines (471, 474)

## Files NOT Changed
Everything else. No schema, no API, no frontend, no test, no index.

## Verified
- Backend healthy post-edit (hot reload)
- Router imports cleanly (`from routers.customers import router` → OK)
- `grep` confirms zero remaining references to old pattern
- No scope expansion

## Scope Expansion
NONE

## Registry Sync
- BUG_REGISTRY_CAMPAIGNS.md: status → ✅ FIXED 2026-11-02
- CR_STATUS_DASHBOARD.md: BUG-038 row updated

```
Bug fix complete: BUG-038
Reproduced: YES
Root cause: CODE_ERROR (variable name typo — phone_match function vs phone_match_doc document)
Files changed: routers/customers.py (2 lines: 471, 474)
Verified: backend healthy, import clean, grep clean
Scope expansion: NONE
Registry sync: YES
Report: final/BUG_038_FIX_REPORT.md
Next: QA re-test (can ride with DQ-1 Wave A CR-113 QA since same function)
```
