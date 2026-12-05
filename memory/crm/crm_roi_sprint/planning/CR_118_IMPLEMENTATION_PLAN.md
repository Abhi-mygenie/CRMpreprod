# CR-118 — IMPLEMENTATION PLAN (Zero-touch restaurant provisioning)

**Status:** `cr118_planning_plan_owner_approval_pending` · **Role:** PLANNING (READ-ONLY) · **Date:** 2026-12-05 · **Risk:** CRITICAL · **Blast radius:** LARGE
**Inputs:** `planning/CR_118_IMPACT_ANALYSIS.md` §11 (locked scope) · amendment A-1…A-6 · code at `main` @ HEAD (line refs re-verified 2026-12-05)
**Code edits made: NONE**

## 1. Preconditions before IMPLEMENTATION (Missing-Prerequisite list)
| # | Prerequisite | Owner of action | Status |
|---|---|---|---|
| P-A | `MONGO_URL` switched to UAT DB (owner Q14) | Owner | ⏳ |
| P-B | Test restaurant id(s) from owner (create allowed) | Owner | ⏳ |
| P-C | Read-only UAT checks (§6) run and clean, or owner rules on findings | Agent (read-only) | ⏳ after P-A |
| P-D | Secret `POS_PROVISION_SECRET` created via secure card (E-1) | Owner via card | ⏳ |
| P-E | Owner approval of this plan (quote) + Mode Transition PLANNING→IMPLEMENTATION | Owner | ⏳ |
| P-F | Owner answers PQ-1…PQ-3 (§8) | Owner | ⏳ |

## 2. Edits (in order)
| E | File | Change | Marker |
|---|---|---|---|
| **E-0** | new `backend/tests/test_cr118_provision.py` | Regression net first (cases V-1…V-11). Live-HTTP style like `test_cr084_cr097.py`: `BASE_URL` from `REACT_APP_BACKEND_URL`, secret from env, test ids from env `CR118_TEST_RESTAURANT_IDS`. Login cases use `test_credentials.md` creds via env. | `# CR-118:` |
| **E-1** | secrets | Request `POS_PROVISION_SECRET` via secure card; backend reads `os.environ['POS_PROVISION_SECRET']` (fail-fast at call time). No `.env` hand-edit. | — |
| **E-2** | `models/schemas.py` (after `TokenResponse` ~L222) | `ProvisionRequest`: `restaurant_id: str` (non-empty), `restaurant_name: str` (non-empty), `email: EmailStr`, `pos_id: str = "0001"`, `pos_name: str = "MyGenie"`, `phone: str = ""`. `ProvisionResponse`: `user_id`, `api_key`, `created: bool`. | `# CR-118:` |
| **E-3** | new `backend/core/provisioning.py` | `provision_tenant(req, provisioned_by) -> (user_doc, created)`: find by `(pos_id, restaurant_id)` → return existing (no change). Else build doc: `id=pos_{pos_id}_restaurant_{restaurant_id}`, `pos_id`, `pos_name`, `restaurant_id`, `api_key=generate_api_key()`, `email`, `restaurant_name`, `phone`, `created_at`, `crm_token_registered_with_pos=True`, `provisioned_by`, `provisioned_at`; `insert_one`; on `DuplicateKeyError` re-read → `created=False`. Then `loyalty_settings.insert_one(default_loyalty_settings(id))` only if none exists. No `password_hash`, no `mygenie_token`, no POS push. | `# CR-118:` |
| **E-4** | new `backend/routers/pos_provision.py` | `POST /pos/restaurants/provision` (`/api` prefix via api_router). Dependency checks header `X-POS-Provision-Secret` with `hmac.compare_digest` vs env → 401 on missing/wrong (secret never logged). Calls `provision_tenant(req, "pos")`. Returns `ProvisionResponse` 200. Log line: user_id, created (no key). | `# CR-118:` |
| **E-5** | `backend/server.py` L16 import + after L176 include + lifespan index block | include `pos_provision.router`; create unique index `users (pos_id, restaurant_id)` name `uniq_users_pos_restaurant`, `partialFilterExpression: {restaurant_id: {$type: "string"}}`, in own try/except that **logs a warning** on failure (not silent `pass`). | `# CR-118:` |
| **E-6** | `backend/routers/auth.py` L358–361 | Remove email fallback: `existing_user` = match by `(pos_id, restaurant_id)` only. Drop unused `local_user` lookup L291. | `# CR-118:` |
| **E-6b** | `backend/routers/auth.py` L347–356 | PQ-2=A: if POS profile has no restaurant (`restaurant_id` empty) → raise HTTPException 403 "No restaurant linked to this login. Please contact support." before any DB write. | `# CR-118:` |
| **E-7** | `backend/routers/auth.py` L424–441 | New-tenant path (login fallback): add `provisioned_by="login_fallback"`, `provisioned_at=now`; `logger.warning("CR-118 login_fallback created tenant user_id=…")`. Rest unchanged (token push, profile sync, loyalty defaults). | `# CR-118:` |
| **E-8** | new `backend/scripts/cr118_one_time_fill.py` | CLI: `--file <csv/json from POS> [--dry-run]`. Validates rows with `ProvisionRequest`; dry-run prints would-create / exists / invalid; real run calls `provision_tenant(row, "pos_bulk")`, throttled (1 row / 100 ms), writes report `memory/crm/crm_roi_sprint/qa/CR118_FILL_REPORT_<ts>.md`. **Each real run needs owner approval (B9).** Output `api_key`s go to a file for POS, never to chat/logs. | `# CR-118:` |

**WILL NOT change:** `routers/pos.py`, `core/auth.py` (`register_crm_token_with_pos`, `verify_pos_auth` untouched), `core/loyalty.py`, WhatsApp/campaign/invoice code, frontend, `_sync_mygenie_profile_fields`, `/auth/me`, regenerate-key flow, CR-129 items.

## 3. Verification matrix
| V | Check | Expected |
|---|---|---|
| V-1 | provision new test id, valid secret | 200, `created:true`, `api_key` starts `dp_live_`, `user_id=pos_0001_restaurant_<id>` |
| V-2 | same id again | 200, `created:false`, same `api_key` |
| V-3 | missing / wrong secret | 401, no doc written |
| V-4 | missing restaurant_id / restaurant_name / email, bad email | 422 |
| V-5 | `pos_id`/`pos_name` omitted | stored `0001` / `MyGenie` |
| V-6 | loyalty settings for new tenant | exist; equal `default_loyalty_settings()` values (masters OFF) |
| V-7 | WhatsApp for new tenant | no `authkey_api_key`, no event map; send_bill resolves OFF |
| V-8 | `GET /api/pos/...` (e.g. customer lookup) with returned `api_key` | 200 (auth accepted) |
| V-9 | 5 parallel provision calls same id | exactly 1 `users` doc, 1 `loyalty_settings` doc |
| V-10 | owner login for a provisioned restaurant | opens that tenant; no CRM→POS push (flag true); `mygenie_token` saved |
| V-11 | owner login for never-provisioned restaurant | tenant created, `provisioned_by=login_fallback`, warning logged |
| V-12 | script dry-run on sample list | report only, 0 writes |
| V-13 | existing login regression (`test_cr084_cr097.py`) | unchanged pass |
| V-14 | login where POS returns no restaurant (mock/unit) | 403 with message, 0 `users` docs written |

## 4. Regression plan
```text
Regression plan: E-0 tests/test_cr118_provision.py (V-1…V-11) + tests/test_cr084_cr097.py + S0 + S1 Auth (login → /me, POS X-API-Key valid/invalid, regenerate key unchanged)
Suites missing: test_synthetic_tenant_qa.py (auth, B7) — replaced by E-0 per owner Q13 "yes"; routers/pos.py NOT touched → pos suites not required
Live third-party calls: POS login only with test_credentials.md account; no WhatsApp/Meta sends
```

## 5. Rollback
New files are additive; revert = remove router include + files. Index can be dropped by name. Auth change E-6/E-7 is ~10 lines, platform rollback available. Provisioned test tenants remain unless owner asks to delete.

## 6. Read-only UAT checks (run after P-A, before E-0)
1. Duplicate `(pos_id, restaurant_id)` groups → if >0 the unique index (E-5) cannot be created → owner ruling.
2. Users without `restaurant_id` or `pos_id` → these were only reachable through the email fallback E-6 removes → **risk of a 2nd tenant on next login** → PQ-1.
3. Users whose `id` ≠ `pos_{pos_id}_restaurant_{restaurant_id}` → report only.
4. Emails shared by >1 user → report only (franchise, expected).

## 7. Effort / order
E-0 → E-1 → E-2 → E-3 → E-4 → E-5 → run V-1…V-9 → E-6/E-7 → V-10/V-11/V-13 → E-8 → V-12 → Regression Gate → QA handover. Est. 1 session.

## 8. Plan questions for owner (nothing assumed)
| # | Question | Options | Rec |
|---|---|---|---|
| PQ-1 | If §6 check 2 finds old accounts that only login-by-email could find, what then? | (a) fix those records first (set `restaurant_id`, per-script approval) (b) keep email fallback only for records without `restaurant_id` | b |
| PQ-2 | If POS login returns no restaurant at all (today it would create `…restaurant_None`) | (a) block login with "No restaurant linked to this login" (b) keep today's behaviour | a |
| PQ-3 | Test tenants after QA | (a) keep (b) delete (per-script approval) | a |

```text
Plan complete: CR-118 IMPLEMENTATION PLAN
Edits: E-0…E-8 · Verification: V-1…V-13 · Files WILL change: 4 new + server.py, schemas.py, auth.py
Regression plan: test_cr118_provision.py + test_cr084_cr097.py + S0 + S1 Auth
Suites missing: test_synthetic_tenant_qa.py → E-0 (owner Q13)
Mode: READ-ONLY held: YES · Code edits made: NONE
Next: owner approval + P-A…P-F → Mode Transition → IMPLEMENTATION
```

## 9. Owner answers (2026-12-05, verbatim)
| PQ | Answer | Locked |
|---|---|---|
| PQ-1 | "check when i swiych to uat data base and let me know" → decide after §6 read-only checks on UAT | ⏳ after P-A |
| PQ-2 | "A" → block login when POS returns no restaurant: 4xx "No restaurant linked to this login. Please contact support." No tenant created | ✅ |
| PQ-3 | "keep its in UAT database" → test tenants kept in UAT | ✅ |
