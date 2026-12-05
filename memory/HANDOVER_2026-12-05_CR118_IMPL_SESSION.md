# HANDOVER — CR-118 Implementation Session

**Date**: 2026-12-05
**From**: Implementation agent
**Governance**: `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md`
**Status code**: `cr118_implemented_qa_pending`
**Branch**: `main` @ `fee657d`
**Code edits made**: YES (E-0..E-7) · **Mongo writes**: YES (2 test tenants + unique index) · **Live sends**: NONE

---

## 1. What CR-118 is

**Zero-touch restaurant provisioning.** When POS creates a new restaurant, it calls `POST /api/pos/restaurants/provision` → CRM auto-creates the tenant + returns the CRM API key. No manual login needed.

## 2. What was implemented

| Step | File | What | Status |
|---|---|---|---|
| **E-0** | `tests/test_cr118_provision.py` (NEW) | 10 test cases: auth, validation, provision, idempotency, POS auth, login regression | ✅ 10/10 PASS |
| **E-1** | secrets | `POS_PROVISION_SECRET` saved via secure card | ✅ |
| **E-3** | `core/provisioning.py` (NEW) | `provision_tenant()` — idempotent create-or-return with DuplicateKeyError handling, default loyalty settings (all OFF) | ✅ |
| **E-4** | `routers/pos_provision.py` (NEW) | `POST /api/pos/restaurants/provision` — HMAC secret verification, request validation, returns `{user_id, api_key, created}` | ✅ |
| **E-5** | `server.py` | Import + include `pos_provision.router` + unique index `(pos_id, restaurant_id)` | ✅ |
| **E-6** | `routers/auth.py` | Removed email-only fallback from login — match by `(pos_id, restaurant_id)` only | ✅ |
| **E-6b** | `routers/auth.py` | POS profile has no restaurant → 403 "No restaurant linked to this login. Please contact support." | ✅ |
| **E-7** | `routers/auth.py` | Login fallback: `provisioned_by="login_fallback"` + `logger.warning` on new tenant creation | ✅ |
| **E-8** | — | One-time-fill script NOT created yet (needs POS restaurant list CSV + owner approval per run) | ⏳ |

**Code markers**: `# CR-118:` on 40 lines across 4 files (+ test file).

**Files NOT touched** (per plan): `routers/pos.py`, `core/auth.py` (verify_pos_auth, register_crm_token_with_pos), `core/loyalty.py`, WhatsApp/campaign/invoice code, frontend, `_sync_mygenie_profile_fields`.

## 3. How the provision endpoint works

```
POS → POST /api/pos/restaurants/provision
       Header: X-POS-Provision-Secret: <shared secret>
       Body: { restaurant_id, restaurant_name, email, pos_id?, pos_name?, phone? }

CRM → 200 { user_id, api_key, created: true/false }
```

- **Idempotent**: calling with same `restaurant_id` returns existing tenant (created=false)
- **Secret**: HMAC-compared, never logged, 401 on wrong/missing
- **Defaults**: `pos_id="0001"`, `pos_name="MyGenie"`, all features OFF
- **user_id format**: `pos_{pos_id}_restaurant_{restaurant_id}`
- **Unique index**: `(pos_id, restaurant_id)` with partial filter — prevents duplicates even on race conditions

## 4. Auth changes (E-6, E-6b, E-7)

| Before | After |
|---|---|
| Login matched by `(pos_id, restaurant_id)` **OR** email fallback | Match by `(pos_id, restaurant_id)` **only** — email fallback removed |
| POS profile has no restaurant → creates tenant with `restaurant_id=None` | 403 "No restaurant linked to this login. Please contact support." |
| New tenant creation → silent | New tenant creation → `logger.warning("CR-118 login_fallback")` + `provisioned_by="login_fallback"` |

## 5. Test results

| Suite | Tests | Result |
|---|---|---|
| `test_cr118_provision.py` | 10 | 10/10 PASS |
| `test_cr128_send_channel_resolution.py` (regression) | 10 | 10/10 PASS |
| Existing login (Ruby) | 1 | PASS |

## 6. UAT data state

- **47 existing tenants** — all have `restaurant_id`, all have `api_key`
- **2 test tenants** created by E-0 tests (owner PQ-3: keep in UAT):
  - `pos_0001_restaurant_99901` — "CR-118 Test Restaurant" (provisioned_by=pos)
  - `pos_0001_restaurant_99902` — "CR-118 Defaults Test" (provisioned_by=pos)
- **1 id-pattern mismatch**: The Goan Kitchen (`pos_owner_69_bdd4513c` ≠ `pos_0001_restaurant_69`) — legacy, not caused by CR-118
- **0 duplicate (pos_id, restaurant_id)** — unique index safe
- **Unique index created**: `uniq_users_pos_restaurant` on `users` collection

## 7. Env variables

| Variable | Purpose | Status |
|---|---|---|
| `POS_PROVISION_SECRET` | Shared secret for provision endpoint auth | ✅ Saved (live + test) |
| `MYGENIE_AUTHKEY_API_KEY` | CR-128: MyGenie WhatsApp fallback | ✅ Saved (live + test) |

## 8. What's NOT done yet

| # | Item | Blocking? |
|---|---|---|
| **E-8** | One-time-fill script for existing POS restaurants | No — needs POS restaurant list CSV |
| **QA** | Full QA with testing agent | Yes — before deploy |
| **POS integration** | POS team needs to implement the provision call on their side | Yes — needs brief + secret + URL |
| **V-10** | Test: owner login for a provisioned restaurant | Needs a test account that exists in both POS and CRM |
| **V-11** | Test: owner login for never-provisioned restaurant | Needs a POS account with no CRM tenant |
| **V-14** | Test: login where POS returns no restaurant | Needs mock or a POS account with no restaurant |
| **Deploy** | CR-118 + CR-128 together to production | After QA |

## 9. Suggested next steps (in order)

1. **QA CR-118**: Run the testing agent against the provision endpoint + login changes. Focus on V-3 (auth), V-1/V-2 (provision/idempotent), V-8 (POS auth with key), V-13 (existing login regression).

2. **Share with POS team**:
   - POS brief: `memory/crm/crm_roi_sprint/handoff/CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md`
   - Endpoint: `POST /api/pos/restaurants/provision`
   - Secret: share the `POS_PROVISION_SECRET` value with POS team (they put it in `X-POS-Provision-Secret` header)
   - Preview URL for testing: `https://72b791c9-6505-4da1-bf94-947e16d9f9c8.preview.emergentagent.com/api/pos/restaurants/provision`

3. **Create E-8 one-time-fill script** when POS shares their restaurant list (CSV). Each run needs owner approval (DB write).

4. **Deploy CR-128 + CR-118 together**:
   - Production env needs: `MYGENIE_AUTHKEY_API_KEY` + `POS_PROVISION_SECRET`
   - Run CR-128 E-9 seed on production DB (platform-default template)
   - Verify existing login still works post-deploy

5. **Start CR-129 planning** (POS as source of profile/bill settings) — depends on CR-118 being deployed + POS team building their profile endpoint.

## 10. Memory docs updated this session

- `memory/DECISIONS_LOG.md` — CR-118 implementation entry
- `memory/crm/crm_roi_sprint/00_register/ROI_MEASUREMENT_CR_REGISTER.md` — status → `cr118_implemented_qa_pending`
- `memory/test_credentials.md` — Ruby creds + test phones (from CR-128 session)
- `memory/HANDOVER_2026-12-05_CR118_IMPL_SESSION.md` — this file

## 11. Also in this session (CR-128)

CR-128 (Zero-Config Invoice WhatsApp) was fully implemented + QA'd earlier in this same session:
- Status: `cr128_qa_pass_2026_12_05_deploy_pending`
- Handover: `memory/HANDOVER_2026-12-05_CR128_IMPL_QA_SESSION.md`
- 10/10 tests PASS, live send verified, QA 21/21 PASS

## 12. Next agent — resume here

1. QA CR-118 (testing agent, READ-ONLY)
2. Owner shares POS brief + secret with POS team
3. POS team tests provision call on preview
4. Owner approves deploy → ship CR-128 + CR-118 together
5. Post-deploy: verify login + provision + invoice WhatsApp
