# HANDOVER — CR-129 Phase 1 Implementation

**Date:** 2026-12-07 · **Role:** INVESTIGATION → IMPLEMENTATION (owner-approved transition)
**Owner quote:** "choose implementation role - approved for phase 1 , ok ask for POS_PROVISION_SECRET will give"
**Status:** `cr129_phase1_impl_complete_qa_pending`
**Branch:** `20261207173057` (local changes not yet pushed — use "Save to GitHub")

## Edits (all marked `CR-129`)
| Step | File | Change |
|---|---|---|
| E-0 | `backend/tests/test_cr129_pos_profile.py` NEW | 27 tests T-1…T-27, synthetic rid 99929 |
| E-1/E-2 | `backend/routers/pos_profile.py` NEW | `PUT /api/pos/restaurants/{rid}`, `GET /{rid}/export`, `GET /export` |
| E-3 | `backend/server.py` | import + include router |
| E-4 | `backend/services/invoice_generator.py` :214, :455 | `bs.get("currency_symbol") or "₹"` |
| E-5 | `frontend/src/pages/ProfilePage.jsx` | currency options ₹/INR, default ₹ |
| E-6 | `backend/migrations/cr129_fix_currency_symbol.py` NEW | dry-run default, `--apply` writes |
| E-7 | ProfilePage.jsx + `frontend/.env` | `REACT_APP_PROFILE_MANAGED_IN_POS=false`; banner + `<fieldset disabled>` + hidden Save/Upload when true |

## REGRESSION RESULT
```text
Scope: CR-129 Phase 1   Files touched: above
S0: PASS (login → /me 200 → /customers 200)   S1: invoice ₹ fallback PASS
Suites: test_cr129_pos_profile 27/27 · test_cr118_provision 10/10* · test_cr129_invoice_regression 13/13 (+4 skip)
        test_cr128_send_channel_resolution 10/10 · test_synthetic_tenant_qa 14/14 +1 skip
FE: V-27 (₹, no Rs.) PASS · V-29 flag false editable PASS · V-30 flag true view-only PASS (flag reverted to false)
Pre-existing: *test_cr118_provision `_base()` lacks /api suffix → run with REACT_APP_BACKEND_URL=http://localhost:8001/api
Verdict: PASS
```

## Deviations
1. Fixture email `cr129@example.com` (plan said `cr129@test.local`, rejected by EmailStr).
2. T-22 reads audit fields from Mongo directly (not in export allowlist).
3. T-27 verified by export read-back.

## Notes / warnings
- E-6 dry-run in preview: 0 "Rs." docs (preview DB is local, not UAT). `--apply` not run — owner OK per run.
- `test_credentials.md` populated with the owner-confirmed Ruby test account.
- F-1 still open: test password hard-coded in `backend/tests/*.py`.
- Startup log shows "Campaign scheduler registered" — verify `CAMPAIGN_SCHEDULER_ENABLED` value is intended (not changed).
- `POS_REQUEST_LOGGING_MASK_HEADERS` should mask `x-pos-provision-secret` (G-10, separate DEPLOYMENT change, not applied).

## Next agent — resume here
1. QA role: run V-1…V-30 (plan §V); testing agent "report only".
2. DEPLOYMENT: CR-118 + CR-128 + CR-129 P1 together; prod needs `POS_PROVISION_SECRET`, `REACT_APP_PROFILE_MANAGED_IN_POS=false`.
3. Post-deploy: owner-approved E-6 `--apply`; confirm POS retry for rid 897.
4. Phase 2 E-8: single-restaurant B1 loop (`GET preprod.mygenie.online/api/v2/pos/restaurants/{rid}/export?pos_id=0001`).

*Code edits: Phase 1 only · Unauthorized changes: NONE*
