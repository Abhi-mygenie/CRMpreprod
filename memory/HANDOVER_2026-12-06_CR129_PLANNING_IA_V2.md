# HANDOVER — CR-129 PLANNING (IA v2 + Implementation Plan)

> **DONE / SUPERSEDED 2026-12-06** — IA v2 + Implementation Plan written. Next: `HANDOVER_2026-12-06_CR129_PLANNING_APPROVAL.md`.

**Date**: 2026-12-06 · **From**: PLANNING agent (IA validation, session closed) · **To**: PLANNING agent (next session)
**Governance**: `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` — run PRE-FLIGHT first
**Status**: `cr129_ia_closed_planning_pending` · **Branch**: `main` (verify sha in pre-flight)
**Code edits**: NONE · **Mongo writes**: NONE · **Mode**: READ-ONLY held

> Supersedes `HANDOVER_2026-12-06_CR129_IMPACT_PLANNING.md` (its decisions D-7/D-8 and some line refs are now outdated — do NOT follow it where it conflicts with this file).

---

## 1. Your job (PLANNING, READ-ONLY)

Produce two docs, then ask the owner to approve. Do not write any code.

1. `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS_v2.md`: the original IA (`CR_129_IMPACT_ANALYSIS.md`) with every ruling in §3 applied.
2. `memory/crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md`: E-0…E-n, edit by edit. Each edit has a file + line ref (re-verify against live code), the exact change, a self-test command and a V-row.

When the owner replies "approved", raise a MODE TRANSITION REQUEST (READ-ONLY → WRITE) for IMPLEMENTATION.

**Read in order:** the governance prompt → intake `crm/crm_roi_sprint/discovery/CR_129_POS_AS_SOURCE_OF_PROFILE_AND_BILL_SETTINGS_INTAKE.md` → `crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS.md` → **`crm/crm_roi_sprint/planning/CR_129_IA_VALIDATION.md` (§3 gaps, §7–§8 rulings = source of truth)** → this file.

## 2. Pre-flight

```bash
sudo supervisorctl status backend frontend; curl -s http://localhost:8001/api/health
curl -s --max-time 8 -o /dev/null -w "HTTP:%{http_code}\n" https://preprod.mygenie.online/
git -C /app log --oneline -1
ls /app/backend/tests/test_cr129_invoice_regression.py /app/backend/tests/test_synthetic_tenant_qa.py /app/backend/tests/test_cr118_provision.py /app/backend/tests/test_cr128_send_channel_resolution.py
# test_credentials.md must be POPULATED; never print the password in docs (mask ***)
```

## 3. ALL rulings locked (do NOT re-ask)

**Base decisions**
- POS is the only writer. CRM keeps a read-only MongoDB copy (the `users` doc, same structure).
- AC-3: a non-empty value overwrites. `""`, `null` and a missing field all preserve. Guard: `if v is not None and v != ""`.
- New router `backend/routers/pos_profile.py`. Never add to `pos.py`.
- Same `POS_PROVISION_SECRET`. Reuse `_verify_provision_secret` (pos_provision.py:36).

**IA-gap rulings (2026-12-06)**

| Gap | Ruling |
|---|---|
| G-2 / Q1 | Links IN Phase 1: `einvoice_link, instagram_link, google_review_link, feedback_link` (top-level on `users`; read at customers.py:1027, campaigns.py:370). D-8 reversed. |
| G-3/G-4 / Q2 | Lookup `{"pos_id", "restaurant_id"}`. `pos_id` defaults to `"0001"`; the planner picks query param vs header and documents it for POS. `pos_id` and `restaurant_id` are NOT updatable. POS may update `email` (EmailStr) and `pos_name`. |
| G-5 / Q3 | **HOLD**: build and test the view-only ProfilePage now, but **release it only on the switch date** (separate release). Receiver + export endpoints ship in Phase 1. |
| G-6 / Q4 | ₹: change the invoice fallback `"Rs."` → `"₹"` (invoice_generator.py:214, 455 — HOTSPOT). Change the ProfilePage default (:32) and options (:25). Add a one-time migration script for the 4 tenants with `"Rs."` (DB write needs owner approval at run time). |
| G-7 / Q5 | date_format allowed: `DD MMM YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD` (invoice_generator.py:136-143). |
| G-8 | Pydantic model with typed Optional fields. `show_*` must be bool. gstin/pan get `.strip().upper()` before the regex (reuse `_PROFILE_VALIDATORS` auth.py:145). Unknown keys are dropped and returned as `ignored_fields`. An empty or all-blank body returns 200 `updated:false`. |
| G-9 / Q6 | Export: single `GET /api/pos/restaurants/{id}/export` + **bulk** export. Use an **explicit allowlist**: 15 business fields + `bill_settings.*` + 4 links. Never include `api_key`, `password_hash`, `mygenie_token` or `meta_*`. |
| G-10 | On 400, `logger.warning` with the field name only (never the value). `$set` also writes `profile_updated_by="pos"` and `profile_updated_at` (UTC ISO). The secret-header log mask is a SEPARATE DEPLOYMENT config item, NOT part of CR-129. |
| G-11 | Logo URL used as-is, `https://` only. Keep legacy `GET /auth/profile/logo/{user_id}` (auth.py:263). |
| G-12 | Merge the payload first, then fill smart defaults only for keys that are still empty. Do NOT persist `invoice_prefix` (invoice_generator works it out at :209/:461). `footer_contact` uses the phone after the merge. |
| G-14 | Return 400 with `detail={"message": ..., "field": ...}`. |
| G-18 | Phase 3 split: E-6 at the switch date (remove both `_sync_mygenie_profile_fields` calls, auth.py:396 and :459, both inside `mygenie_login`). E-7 after clean validation (remove `PUT /auth/profile` :162 and `POST /auth/profile/logo` :226). |

## 4. Verified code facts (2026-12-06)

- Line counts: auth.py 503 · pos.py 3770 · invoice_generator.py 822 · server.py 252 · ProfilePage.jsx 326.
- server.py: imports at line 17 (`from routers import pos_provision`); include at :211. Add the pos_profile import and include the same way.
- Router prefix is `/pos/restaurants` (not `/api/pos`).
- ProfilePage.jsx (correct refs):
  - imports :1-11
  - ToggleRow :62-66
  - state vars :80-83
  - helpers `set/setB/clearError` :105-107
  - `validateField` :109
  - `handleGstinBlur` :123
  - `handleSaveProfile` :133
  - `handleSaveBillSettings` :149
  - `handleLogoUpload` :159
  - State `<Select>` :204
  - onBlur on pincode/fssai/pan :215, 220, 221
  - Save Profile :225
  - logo upload :250-251
  - color pickers :266, 273
  - toggles :282-288
  - currency/date Selects :294, 302
  - terms `<textarea>` :312
  - Save Bill :318
  - `toast`, `api` and `refreshUser` are only used in the save handlers, so they become unused.
  - No other frontend file calls `/auth/profile`.
- UAT DB (read-only):
  - 49 users, all with a string `restaurant_id`, and pos_id is always `"0001"`
  - unique index `uniq_users_pos_restaurant`
  - 5 have bill_settings; currency is `"Rs."` in all 4 that store one
  - date_format is only DD MMM YYYY
  - no tenant has any links values
  - logos are a mix of S3 URLs and the legacy `/api/auth/profile/logo/...` path

## 5. Verification matrix — must include

- V-1 to V-16 from the original IA.
- Plus these new rows:
  - AC-5: campaign variables update without re-login
  - secret not configured → 500
  - empty/all-blank body → 200 `updated:false`
  - `pos_id` in body is ignored or rejected
  - bool type check
  - lowercase GSTIN is normalised
  - links round-trip
  - bulk export has no secrets
  - ₹ fallback works for a tenant with no bill_settings
  - date format `YYYY-MM-DD` is accepted

## 6. Regression plan

- E-0: write a new suite `backend/tests/test_cr129_pos_profile.py` as the first IMPLEMENTATION step. Use the env vars for credentials; don't hard-code them.
- Gate suites: `test_cr129_invoice_regression.py` (required for the invoice_generator ₹ change), `test_cr118_provision.py`, `test_cr128_send_channel_resolution.py`, `test_synthetic_tenant_qa.py`, plus S0.
- ProfilePage: there is no FE test framework, so this is an owner-exception. Use a screenshot/testing-agent check instead.

## 7. Out of scope / separate items

- **F-1**: the test password is hard-coded in 10 `backend/tests/*.py` files. Register it separately and fix it via the REGRESSION role.
- Adding `x-pos-provision-secret` to `POS_REQUEST_LOGGING_MASK_HEADERS`: approved, as a DEPLOYMENT config change.
- Loyalty settings and the API-key regenerate button stay CRM-editable.
- External dependencies:
  - CR-118 must be live in production before CR-129 goes live.
  - Phase 2 needs the POS B1 endpoint.
  - Phase 3 and the view-only release need the switch date.

## 8. Session close (this session)

- Validated the IA and found 18 gaps. The owner ruled on all of them, and the IA gate is CLOSED.
- Masked credentials across 69 memory docs.
- Updated: `CR_129_IA_VALIDATION.md` §7-§8, DECISIONS_LOG (4 entries), register row 83, dashboard, intake doc, PRD.
- Code edits: NONE · Mongo writes: NONE · Live sends: NONE.
