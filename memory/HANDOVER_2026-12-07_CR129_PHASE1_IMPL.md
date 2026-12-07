# HANDOVER — 2026-12-07 — CR-129 Phase 1 IMPLEMENTATION

**Roles:** INVESTIGATION (READ-ONLY) → IMPLEMENTATION (WRITE). Transition approved by owner, verbatim: *"read memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md and choose implementation role - approved -phase 1"*
**CR:** CR-129 · **Status:** `cr129_phase1_impl_complete_qa_pending` · **Risk:** CRITICAL (invoice hotspot)
**Plan:** `crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md` (Phase 1 = E-0…E-7)

## Edits (all carry `# CR-129:` / `// CR-129` markers)
| Step | File | Result |
|---|---|---|
| E-0 | `backend/tests/test_cr129_pos_profile.py` NEW | 27 tests (T-1…T-27) |
| E-1 | `backend/routers/pos_profile.py` NEW | `PUT /api/pos/restaurants/{rid}?pos_id=0001` |
| E-2 | same | `GET /api/pos/restaurants/export`, `GET /api/pos/restaurants/{rid}/export` |
| E-3 | `backend/server.py` | import + include_router after CR-118 |
| E-4 | `backend/services/invoice_generator.py` L214, L455 | `bs.get("currency_symbol") or "₹"` |
| E-5 | `frontend/src/pages/ProfilePage.jsx` | options `[₹, INR]`, default ₹ |
| E-6 | `backend/migrations/cr129_fix_currency_symbol.py` NEW | dry-run default, `--apply` writes. Preview dry-run: 0 docs (plan expected 4 on UAT/prod) |
| E-7 | ProfilePage.jsx + `frontend/.env` `REACT_APP_PROFILE_MANAGED_IN_POS=false` | banner + 2 fieldsets + hidden Save/Upload when `true` |

## Deviations from plan (documented)
1. **Export includes `profile_updated_by` / `profile_updated_at`**: T-22 requires reading audit fields back via GET export. No secrets are added.
2. **Fixture email** is `cr129@example.com`, not `cr129@test.local`, because EmailStr rejects the reserved `.local` domain.
3. **`POS_PROVISION_SECRET` was missing** from this pod (it was also missing for CR-118, where it returned 500). The owner added it via the secret panel this session.
4. **POS brief corrected** (`frontend/public/CR129_POS_CRM_BRIEF.md`) to match the approved plan and code:
   - boolean `null` now **preserves** (the brief had said 400);
   - the 401/500 `detail` texts now match the CR-118 function.
   - **Re-send the brief to POS.**

## REGRESSION RESULT
```text
Scope: CR-129 Phase 1     Files touched: pos_profile.py, server.py, invoice_generator.py, ProfilePage.jsx, frontend/.env, migrations/cr129_fix_currency_symbol.py, tests/test_cr129_pos_profile.py
S0: PASS (health, Ruby login, /profile renders, 0 console errors)  S1: invoice PASS (unit) / POS provisioning PASS
Suites: test_cr129_pos_profile 27/27 · test_cr129_invoice_regression 14 pass + 3 skip · test_cr118_provision 10/10 · test_cr128_send_channel_resolution 10/10 · test_synthetic_tenant_qa 14 + 1 skip
FE: V-29 flag false PASS (testing agent iteration_4) · V-30 flag true PASS (main-agent screenshot, flag reverted to false)
Pre-existing (unchanged): invoice 3 integration skips "No invoice_token"; Ruby Save Profile blocked by Ruby's invalid stored GSTIN/FSSAI ('GSTIN1234'/'FSSAI1234')
Missing suites: ProfilePage.jsx → owner exception (no FE framework; screenshot + testing agent)
Verdict: PASS
```
**Harness note:** the suites use different base-URL conventions. Run cr118 and cr129_pos_profile with `REACT_APP_BACKEND_URL=<url>/api`. Run invoice_regression, synthetic_tenant_qa and cr128 with `<url>`, no `/api`.

## Data side effects (owner to decide)
- **Synthetic tenants:** 99929 (suite fixture) and 99930 (T-21 repro). Clean them up with the CR-118 test-tenant cleanup.
- **Ruby `bill_settings` reshaped** by the testing agent's UI Save:
  - before: `{footer_message:'CR129-test-dc0210'}` (left over from an earlier session);
  - now: the full default set, with `tagline` restored to `''`. Rendered invoice values are unchanged.
  - Restoring the old shape is a DB write: **owner approval needed**.

## Next agent — resume here
1. QA role: independent QA of Phase 1 against §V V-1…V-30 (backend already green).
2. Release: deploy only after CR-118 is live in production. Production needs `POS_PROVISION_SECRET` and `REACT_APP_PROFILE_MANAGED_IN_POS=false`.
3. After deploy: run E-6 dry-run on production → owner OK → `--apply`.
4. Phase 2 E-8: write exact steps against POS B1 (`GET https://preprod.mygenie.online/api/v2/pos/restaurants/{rid}/export?pos_id=0001`).
5. Phase 3 stays locked: needs a clean V-31 + an agreed switch date + a Q129-12 decision.
