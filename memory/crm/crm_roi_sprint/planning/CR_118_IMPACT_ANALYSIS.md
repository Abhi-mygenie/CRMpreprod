# CR-118 — IMPACT ANALYSIS (Zero-touch restaurant provisioning)

**Status:** `cr118_planning_plan_owner_approval_pending` · **Role:** PLANNING (READ-ONLY) · **Date:** 2026-12-05 · **Risk:** CRITICAL
**Inputs:** `discovery/SESSION_2026_10_10_INTAKE_BUG038_BUG040_CR118.md` §2 · `discovery/CR_118_AMENDMENT_2026_12_05_INTAKE.md` (A-1…A-6) · `handoff/CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md` · code at `main` @ `545a19c`
**Code edits made: NONE** · Mongo writes: NONE

## 0. Pre-flight
```text
PRE-FLIGHT — MyGenie CRM
Repo state: branch main @ 545a19c · local vs remote: DIRTY (untracked .env, yarn.lock, .emergent/cron — env/deploy only)
Services: backend up · frontend up · /api/health ok · Mongo reachable
Env: required keys present · placeholders: NONE seen
Credentials: test_credentials.md POPULATED
Owner request: "choose planning role for imapct analsyis of CR 118 … post IA ask any doubt questions do not assume anythg"
Role: PLANNING  Mode: READ-ONLY  Risk: CRITICAL  Registered ID: CR-118
Prerequisites missing: regression suites for auth.py / pos.py (see §7)
```
**Finding D-18 (doc vs reality):** Part B1/B9 says preview = shared live DB. In this pod `MONGO_URL` is the **platform-local DB with 0 `users`**, 0 indexes. → Q14.

## 1. What CR-118 must deliver (from intake, no additions)
| # | Item | Source |
|---|---|---|
| S-1 | `POST /api/pos/restaurants/provision`, server-to-server, shared secret | A-1 |
| S-2 | Creates tenant (`users` doc) + `api_key` + loyalty settings; returns `api_key`; idempotent | A-1 |
| S-3 | `pos_id`/`pos_name` from request (no hardcode for provisioned tenants) | A-4 |
| S-4 | Defaults ALL OFF (loyalty, WhatsApp) | A-6 |
| S-5 | Login fallback: login still creates tenant if not provisioned; logged | A-2 |
| S-6 | One-time data fill for existing POS restaurants | A-3 |
| S-7 | Historical order/customer sync via P-8 | original CR-118 (b) — not re-confirmed → Q10 |

## 2. Code reality (verified today)
| Area | Where | Fact |
|---|---|---|
| Tenant creation | `routers/auth.py` `mygenie_login` L282–505 | Only path that inserts `users` (L441). Needs POS login + profile call first. |
| Tenant id | auth.py L353–356 | `pos_id="0001"`, `pos_name="MyGenie"` hardcoded; `id = pos_{pos_id}_restaurant_{restaurant_id}` |
| Existing-tenant match | auth.py L291, L359–361 | by `(pos_id, restaurant_id)` **then fallback by `email`** |
| API key | `core/auth.py:44` `generate_api_key()` → `dp_live_…` | |
| POS auth | `core/auth.py:93` `verify_pos_auth` | finds user by `api_key` — provisioned tenant usable immediately |
| Token push | `core/auth.py:136` `register_crm_token_with_pos` | needs `mygenie_token` (user's POS login token) in header; sets `crm_token_registered_with_pos`. Login L384 skips push when flag true. |
| Loyalty defaults | `core/loyalty.py:27` → `LoyaltySettings` `schemas.py:995` | `loyalty_enabled/coupon_enabled/wallet_enabled = False`; sub-flags `birthday/anniversary/first_visit/feedback_bonus_enabled = True` but jobs gate on `loyalty_enabled` first (`core/loyalty_jobs.py:29,136`) |
| WhatsApp | `core/whatsapp.py:791–823`, CR-128 `:542–553` | sends need `authkey_api_key` + event map; CR-128 D1: missing `invoice_whatsapp_enabled` ⇒ OFF when no own key → new tenant is already OFF |
| Scheduler | `core/scheduler.py:34` | iterates **all** `users` with loyalty settings → provisioned tenants included (all-off ⇒ no effect) |
| Customer sync | `routers/customers.py:205, 754–766` | needs `mygenie_token` → **cannot run for a provisioned tenant until the owner logs in once** |
| `/auth/me`, `UserResponse` | auth.py L114, schemas.py ~L195 | needs `created_at`, `email`, `restaurant_name` |
| Indexes | `users` | **none** (no unique on `id`, `api_key`, `(pos_id, restaurant_id)`) → idempotency must be enforced in code or by a new index |
| Self-registration | CR-097 (auth.py L104) | removed — provision must not be callable by the public |

## 3. Impact by file (preliminary — final list in Implementation Plan)
| File | Risk (Part C) | Change | Why |
|---|---|---|---|
| new `routers/pos_provision.py` (rec) **or** `routers/pos.py` | new file: HIGH · pos.py: CRITICAL | S-1/S-2/S-3/S-4 | → Q1 |
| `routers/auth.py` | CRITICAL | move tenant-create into shared helper; fallback log (S-5); maybe pos_id handling (Q3) | |
| `core/auth.py` | CRITICAL | secret check dependency | |
| `server.py` | LOW | include new router | only if new file |
| `models/schemas.py` | HIGH | `ProvisionRequest/Response` models | contract |
| `backend/.env` / secrets | — | new `POS_PROVISION_SECRET` | Q2 |
| new `scripts/cr118_one_time_fill.py` (if Q11 = list) | CRITICAL (DB write) | S-6 | |
| new `backend/tests/test_cr118_*.py` | — | E-0 regression net | §7 |
**WILL NOT change:** frontend, invoices, campaigns, WhatsApp send path, loyalty math, CR-129 items.

## 4. Data model impact
New fields on `users` (proposed, need ruling Q9/Q12): `provisioned_by` (`pos` | `login_fallback`), `provisioned_at`. Provisioned tenant will NOT have: `password_hash`, `mygenie_token`, `first_name`, `last_name`, `last_login`. Possible new unique index on `id` / `(pos_id, restaurant_id)` (Q7).

## 5. Behaviour matrix (to confirm)
| Case | Proposed behaviour |
|---|---|
| New restaurant, valid secret | 200 `{user_id, api_key, created:true}` |
| Same restaurant again | 200 same `api_key`, `created:false`, no change |
| Wrong/missing secret | 401 |
| Missing required field | 422 |
| Email already used by another restaurant | **?** → Q4 |
| Owner logs in after provision | matched by `(pos_id, restaurant_id)`; token push skipped if flag true; profile synced |
| Owner logs in, never provisioned | tenant created as today + log (S-5) |

## 6. Risks
| # | Risk | Mitigation |
|---|---|---|
| R-1 | Duplicate tenant if POS `pos_id` ≠ login hardcode `0001` and email differs | Q3 |
| R-2 | Race: two provision calls at once → two docs (no unique index) | unique index or upsert (Q7) |
| R-3 | Secret leak = anyone can create tenants | env secret, constant-time compare, never logged |
| R-4 | Provisioned tenants have no `mygenie_token` → customer/order sync not possible until first login | Q10 |
| R-5 | One-time fill writes ~110+ tenants on live DB | per-run owner approval, dry-run report first (Q11) |
| R-6 | Shared live DB (if preprod points there) — test tenants pollute real data | Q14 |

## 7. Regression plan
- Touched hotspots: `routers/auth.py`, `core/auth.py` (CRITICAL), `routers/pos.py` only if Q1 = pos.py.
- B7 requires `test_synthetic_tenant_qa.py` (auth) and `test_cr079_081_080.py`, `test_bugs_020_023_cr069_073.py` (pos) → **all ABSENT** in `backend/tests/` (24 files present).
- Present & relevant: `tests/test_cr084_cr097.py` (10 tests incl. login).
- **Suites missing:** auth + pos suites → Regression Gate would be `BLOCKED`. Proposal **E-0**: new `tests/test_cr118_provision.py` (contract, idempotency, secret, defaults all-off, login fallback, login-after-provision) + run `test_cr084_cr097.py` + S0 + S1 Auth. → Q13.

```text
Regression plan: E-0 test_cr118_provision.py + test_cr084_cr097.py + S0 + S1 Auth (+ S1 POS if pos.py touched)
Suites missing: test_synthetic_tenant_qa.py, test_cr079_081_080.py, test_bugs_020_023_cr069_073.py
Mode: READ-ONLY held: YES · Code edits made: NONE
Next: owner answers Q1–Q14 → Implementation Plan
```

## 8. Owner questions (nothing assumed — each needs your answer)
| # | Question | Options | Rec |
|---|---|---|---|
| Q1 | Where should the new endpoint live? | (a) new file `routers/pos_provision.py` (b) inside `routers/pos.py` (CRITICAL, no suites) | a |
| Q2 | Shared secret: header name and who creates the value? One secret for all POS? | (a) `X-POS-Provision-Secret`, CRM generates, one value (b) other | a |
| Q3 | What `pos_id` will POS send — always `0001`? Should login keep hardcoding `0001`? | (a) always `0001`, login unchanged (b) varies → login must take pos_id from POS too | needs POS answer |
| Q4 | Same email on 2 restaurants (multi-outlet owner) — allowed? | (a) allow (b) reject 409 | needs your answer |
| Q5 | Which fields are required in provision? Can email be missing? | (a) restaurant_id, pos_id, restaurant_name, email required (b) only restaurant_id, pos_id | needs your answer |
| Q6 | Token handover: return `api_key` in response only, or also keep CRM→POS push? Mark `crm_token_registered_with_pos=true`? | (a) response only + flag true (b) both | a |
| Q7 | Add unique DB index on `(pos_id, restaurant_id)` to stop duplicates? (schema change on live DB) | (a) yes (b) code check only | a |
| Q8 | "All off": keep model defaults (master toggles off, sub-bonus flags on but inactive) or force every flag off? Set `invoice_whatsapp_enabled=false` explicitly? | (a) model defaults + explicit WA false (b) force all false | needs your answer |
| Q9 | Original CR-118 proposed `activated:false` + "visible before activation?" Keep an activation state? | (a) no activation state, only `provisioned_by/at` (b) add activation | needs your answer |
| Q10 | Historical order/customer sync (original scope b, POS P-8) — keep in CR-118 or split? Provisioned tenants can't sync until first login. | (a) split to a later CR (b) keep | needs your answer |
| Q11 | One-time fill: POS calls endpoint per restaurant, or POS sends list and CRM script runs? Throttle? | (a) POS calls (b) list + script | needs POS answer |
| Q12 | Login-fallback log: log line only, or also mark tenant `provisioned_by:"login_fallback"`? | (a) both (b) log only | needs your answer |
| Q13 | Approve E-0 (build `test_cr118_provision.py`) before code, or written exception? | (a) E-0 (b) exception | a |
| Q14 | Preview DB here is local and empty. Is it OK to build and test on it? Is production `crm.mygenie.online` the URL POS will call? | yes/no | needs your answer |

## 9. Owner answers — round 1 (2026-12-05, verbatim)
| Q | Answer | Locked? |
|---|---|---|
| Q1 | "sepaerte file" → new `routers/pos_provision.py` | ✅ |
| Q3 | "what do we use right now same we will send and that will be default" → POS sends `0001`; default `0001` if missing; login keeps `0001` | ✅ |
| Q4 | "no for now franchoise will have singel login id but internally 3 different for 3 diufferent restutants in POS" | ⏳ re-confirm meaning |
| Q6 | "why we push it craeted one time and stored in POS" → return `api_key` in response only; no CRM→POS push for provisioned tenants | ⏳ confirm |
| Q11 | "send us list for existing" → POS sends list; CRM script runs (per-run approval) | ✅ |
| Q12 | "ok" → log + mark `provisioned_by:"login_fallback"` | ✅ |
| Q13 | "yes" → E-0 tests first | ✅ |
| Q2, Q5, Q7, Q8, Q9, Q10, Q14 | owner asked for explanation | ⏳ re-asked in plain words |

## 10. Owner answers — round 2 (2026-12-05, verbatim)
| Q | Answer | Locked? |
|---|---|---|
| Q2 | "is that standard way" | ⏳ explained; awaiting OK |
| Q4 | "3 spearte" → 3 restaurants = 3 CRM tenants (same login email possible) | ✅ (new risk R-7 below) |
| Q5 | "ok" → required: restaurant_id, restaurant_name, email; defaults pos_id `0001`, pos_name `MyGenie`, phone blank | ✅ |
| Q6 | "yes no push" → api_key in response only; flag `crm_token_registered_with_pos=true` | ✅ |
| Q7 | "yes add rule" → unique index `(pos_id, restaurant_id)` | ✅ |
| Q8 | "how it works now ?" | ⏳ explained; awaiting choice |
| Q9 | "no such step" → no activation state | ✅ |
| Q10 | "Drop the past-data import from CR-118 … later in different cr wie will handle it" → scope S-7 REMOVED; future CR | ✅ |
| Q14 | "i will chane in env wioth uat db" → owner switches MONGO_URL to UAT DB | ⏳ cleanup of test tenants + prod URL open |

**R-7 (new, from Q4):** 3 tenants may share one email. Login matches `(pos_id, restaurants[0].id)` first, then **falls back to email** (auth.py L359–361) → if outlet #1 isn't in CRM yet, login could open outlet #2's account. Also login only ever opens `restaurants[0]`. → Q15, Q16.

## 11. Owner answers — round 3 (2026-12-05, verbatim) → IA CLOSED
| Q | Answer | Locked |
|---|---|---|
| Q2 | "OK with the shared secret?" → shared secret header `X-POS-Provision-Secret`, one value for all POS, CRM generates, stored as secret `POS_PROVISION_SECRET` | ✅ |
| Q8 | "Keep exactly today's defaults" → `default_loyalty_settings()` unchanged (masters OFF, 4 sub-bonuses ON-but-inactive); WhatsApp OFF by existing CR-128 rule | ✅ |
| Q14 | "i will give u restutant id for testing ok to craete restuarnt also" → owner switches MONGO_URL to UAT; owner gives test restaurant_id(s); OK to create those tenants | ✅ (prod URL still open — non-blocking) |
| Q15 | "the email lookup and matching by restaurant ID only. → every restutant ahve email id right" → login matches by `(pos_id, restaurant_id)` only; email fallback removed. Note: email = POS login `emp_email`, shared by franchise outlets, so not unique per restaurant | ✅ |
| Q16 | "later" → outlet picker at login = future CR | ✅ |

### Final locked scope for Implementation Plan
1. E-0 tests `tests/test_cr118_provision.py` first.
2. New `routers/pos_provision.py`: `POST /api/pos/restaurants/provision`, secret header, required `restaurant_id, restaurant_name, email`; defaults `pos_id=0001`, `pos_name=MyGenie`, `phone=""`.
3. Creates tenant + `api_key` + `default_loyalty_settings()`; `crm_token_registered_with_pos=true`; `provisioned_by="pos"`, `provisioned_at`; returns `{user_id, api_key, created}`; idempotent; no push.
4. Unique index `(pos_id, restaurant_id)` on `users`.
5. Login: match by `(pos_id, restaurant_id)` only (remove email fallback); if missing → create as today + log + `provisioned_by="login_fallback"`.
6. One-time fill script from POS list (dry-run report, per-run owner approval).
OUT: past-data import (future CR), outlet picker (future CR), CR-129 items.
