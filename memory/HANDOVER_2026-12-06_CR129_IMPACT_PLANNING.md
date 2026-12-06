# HANDOVER — CR-129 Impact Analysis + Line-by-Line Planning

> **SUPERSEDED 2026-12-06** by `HANDOVER_2026-12-06_CR129_PLANNING_IA_V2.md` (D-7/D-8 and line refs outdated).

**Date**: 2026-12-06
**From**: QA + INTAKE agent (session close)
**To**: PLANNING agent (next session)
**Governance**: `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` — read this first, every session
**Status**: `cr129_intake_closed_planning_pending`
**Branch**: `main` @ `d74f750`
**Code edits made**: NONE
**Mongo writes**: NONE

---

## 1. Your role and what to produce

**Role: PLANNING (READ-ONLY)**

Produce two documents and get owner approval before any code is written:

1. `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS.md`
   Before/after for every surface that changes. Screenshots or ASCII diagrams welcome.

2. `memory/crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md`
   Edit-by-edit, E-1 through E-8, each with: file + line reference, exact change, self-test command, verification item.

Once the owner says “approved” (verbatim) → mode transitions to IMPLEMENTATION.

---

## 2. Pre-flight (run before anything else)

```bash
# 1. Services
sudo supervisorctl status backend frontend
curl -s http://localhost:8001/api/health

# 2. preprod.mygenie.online (must be UP before any login test)
curl -s --max-time 8 -o /dev/null -w "HTTP:%{http_code} TIME:%{time_total}s" \
  https://preprod.mygenie.online/

# 3. Credentials
cat /app/memory/test_credentials.md

# 4. Suites exist
ls /app/backend/tests/test_cr129_invoice_regression.py \
      /app/backend/tests/test_synthetic_tenant_qa.py

# 5. CR-118 must be deployed to production before CR-129 E-1 is coded.
#    Check: is CR-118 live on crm.mygenie.online?
#    If not → note it, still write the plan, flag the deployment dependency.
```

---

## 3. All decisions already locked (do not re-ask the owner)

| Decision | Value | Source |
|----------|-------|--------|
| POS is sole writer of profile + bill_settings | Yes | Intake 2026-12-05 |
| CRM keeps read-only MongoDB copy | Yes — required for invoices/campaigns/schedulers | 2026-12-06 |
| POS can overwrite any field | Yes | 2026-12-06 |
| AC-3: blank/missing/null → preserve; non-empty → overwrite (fully non-destructive) | Locked | 2026-12-06 |
| `/profile` page → view-only, "Managed in POS" banner | Yes | Intake 2026-12-05 |
| ₹ font in WeasyPrint | Verified — not a blocker | 2026-12-06 |
| Auth secret: same `POS_PROVISION_SECRET` as CR-118 | Yes | intake doc |
| New router file (not inside pos.py) | Yes — pos.py is 3,770 lines, too risky | 2026-12-06 handover |
| Phase 1 is POS-independent | Yes — build now | 2026-12-06 |
| Phase 2 (validation diff) needs POS B1 endpoint | Yes — blocked on POS | Intake |
| Phase 3 (remove CRM edit paths) needs switch date | Yes — blocked on POS | Intake |
| Do NOT remove `_sync_mygenie_profile_fields` or `PUT /auth/profile` in Phase 1 | Correct — Phase 3 only | 2026-12-06 |

**All decisions are locked. No open questions remain for the owner before planning starts.**

---

## 4. Exact files and what changes in each phase

### Phase 1 — Build now (POS-independent)

#### E-1: NEW file `backend/routers/pos_profile.py`

Create this file (do NOT touch pos.py). Single endpoint:

```
PUT /api/pos/restaurants/{restaurant_id}
Header: X-POS-Provision-Secret: <shared secret>
Body: partial JSON (any subset of fields below)

Logic:
  1. Verify secret — reuse verify_pos_provision_secret() from pos_provision.py
  2. Look up user: db.users.find_one({"restaurant_id": restaurant_id})
     If not found → 404 {"detail": "Restaurant not found"}
  3. Validate non-empty fields using _PROFILE_VALIDATORS (import from auth.py)
     Extra validators: header_color/accent_color must match ^#[0-9A-Fa-f]{6}$
     date_format must be one of: DD MMM YYYY / DD/MM/YYYY / MM/DD/YYYY
  4. Apply smart defaults for fields NOT already set in DB and NOT in payload:
     See defaults table in §5 below
  5. Build $set dict: iterate payload, skip None and "", include non-empty values
     Rule: `if value is not None and value != "":` → include in $set
     (null = preserve, blank = preserve, non-empty = overwrite — fully non-destructive)
  6. db.users.update_one({"restaurant_id": restaurant_id}, {"$set": set_dict})
  7. Return 200 {"updated": true, "user_id": user["id"]}

Error responses:
  401 — missing or wrong secret
  404 — restaurant_id not in users collection
  400 — {"detail": "Invalid GSTIN: ...", "field": "gstin"}
```

All fields POS can send:
```
Top-level on users doc:
  restaurant_name, email, phone, gstin, legal_name, state,
  address_line1, address_line2, city, pincode, fssai_license,
  pan, vat_number, pos_id, pos_name

Inside bill_settings sub-doc (prefix with "bill_settings."):
  invoice_prefix, date_format, currency_symbol,
  bill_logo_url, header_color, accent_color, tagline,
  footer_message, footer_contact, terms_and_conditions,
  show_gstin, show_fssai, show_sac_code, sac_code,
  show_customer_gstin, show_amount_in_words, show_veg_dots,
  show_loyalty_section, social_instagram, social_google_review

Links (top-level on users doc or in a links sub-doc — verify in Planning):
  einvoice_link, instagram_link, google_review_link, feedback_link
```

#### E-2: SAME file `backend/routers/pos_profile.py` — add export endpoint

```
GET /api/pos/restaurants/{restaurant_id}/export
Header: X-POS-Provision-Secret: <shared secret>
Auth: same secret verify
Logic: db.users.find_one({"restaurant_id": restaurant_id})
Return: all profile + bill_settings fields (the full current DB copy)
```

#### E-3: MODIFY `backend/server.py`

Add one import and one router include (same pattern as pos_provision):
```python
from routers import pos_profile  # CR-129
# in include_router section:
app.include_router(pos_profile.router, prefix="/api/pos", tags=["POS Profile"])
```

#### E-4: MODIFY `frontend/src/pages/ProfilePage.jsx` (326 lines)

Make the page view-only. Specific lines to change:

| Line | Today | After CR-129 |
|------|-------|-------------|
| 80–82 | `savingProfile`, `savingBill`, `uploadingLogo` state | Remove these 3 state vars |
| 83 | `logoInputRef` | Remove |
| 105–107 | `set()`, `setB()`, `clearError()` helpers | Remove |
| 109–131 | `validateField()`, `handleGstinBlur()` | Remove |
| 133–148 | `handleSaveProfile()` | Remove |
| 149–165 | `handleSaveBillSettings()` | Remove |
| ~166–180 | `handleLogoUpload()` | Remove |
| All `<Input onChange=...>` | editable inputs | Add `readOnly` prop, remove `onChange` |
| All `<Switch onCheckedChange=...>` | editable toggles | Add `disabled` prop, remove `onCheckedChange` |
| Line 225–226 | `<Button>Save Profile</Button>` | Remove entirely |
| Line 250–252 | `<input ref=... /><Button>Upload Image</Button>` | Remove entirely |
| Line 318–319 | `<Button>Save Bill Settings</Button>` | Remove entirely |
| Top of return | Nothing | Add banner: `<div ...>Profile is managed in POS. Contact support to update.</div>` |

Keep all `<Label>`, `<Input value=...>` (read-only), and `<Switch checked=...>` (disabled) display elements.
Remove imports that become unused: `Upload`, `Image`, `useRef`, `useState` setters (keep state for display reads).

---

### Phase 2 — After POS builds B1 (server-side profile-by-restaurant_id endpoint)

#### E-5: NEW script `backend/migrations/cr129_validate_pos_crm_diff.py`

For each restaurant:
  1. Fetch profile from POS B1 endpoint
  2. Fetch CRM copy from MongoDB
  3. Diff field-by-field
  4. Report: matched / differs / missing
Run repeatedly until clean before switch date.

---

### Phase 3 — Switch date (owner sets date, POS starts sending)

#### E-6: MODIFY `backend/routers/auth.py`

- Lines 63–61: Remove `_sync_mygenie_profile_fields()` function body (keep stub with comment)
- Line 396: Remove `await _sync_mygenie_profile_fields(...)` call in `login()`
- Line 459: Remove `await _sync_mygenie_profile_fields(...)` call in `mygenie_login()`

#### E-7: MODIFY `backend/routers/auth.py`

- Line 162: Remove `PUT /api/auth/profile` endpoint
- Line 226: Remove `POST /api/auth/profile/logo` endpoint
- Line 263: **KEEP** `GET /api/auth/profile/logo/{user_id}` — legacy URL support (some tenants still have this as their logo URL)

#### E-8: Cleanup

- Remove E-5 validation script from active use
- Update frontend imports that called the removed endpoints

---

## 5. Smart defaults table (apply in E-1 when field not already set in DB)

| Field | Default |
|-------|---------|
| `bill_settings.invoice_prefix` | First 2 chars of `restaurant_name` uppercased, else `INV` |
| `bill_settings.date_format` | `DD MMM YYYY` |
| `bill_settings.currency_symbol` | `₹` |
| `bill_settings.show_gstin` | `true` |
| `bill_settings.show_fssai` | `true` |
| `bill_settings.show_sac_code` | `true` |
| `bill_settings.show_customer_gstin` | `true` |
| `bill_settings.show_amount_in_words` | `true` |
| `bill_settings.show_veg_dots` | `true` |
| `bill_settings.show_loyalty_section` | `true` |
| `bill_settings.header_color` | `#2B2B2B` |
| `bill_settings.accent_color` | `#F26B33` |
| `bill_settings.footer_contact` | value of `phone` field |
| All other fields | blank / no default |

**Apply defaults ONLY if field is not already set in DB.** Do not overwrite existing values with defaults.

---

## 6. Validation rules for E-1 (re-use from auth.py + extend)

```python
# Already in auth.py _PROFILE_VALIDATORS (import and reuse):
gstin    → ^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$
pincode  → ^[1-9][0-9]{5}$
fssai    → ^[0-9]{14}$
pan      → ^[A-Z]{5}[0-9]{4}[A-Z]$

# New validators to add in pos_profile.py:
header_color  → ^#[0-9A-Fa-f]{6}$
accent_color  → ^#[0-9A-Fa-f]{6}$
date_format   → must be in {"DD MMM YYYY", "DD/MM/YYYY", "MM/DD/YYYY"}

# Rule for all: blank (""), None, and null are ALWAYS accepted (skip validation AND skip $set)
# Only validate AND write when value is non-empty string / non-None bool or int
```

---

## 7. Verification matrix (map to acceptance criteria)

| V-# | Test | Maps to AC |
|-----|------|------------|
| V-1 | PUT /pos/restaurants/{id} valid fields → 200, DB updated | AC-1 |
| V-2 | Invalid GSTIN → 400 with field name | AC-2 |
| V-3 | Invalid color (#GGG) → 400 | AC-2 |
| V-4 | Blank `""` field → 200, existing DB value preserved | AC-3 |
| V-5 | `null` field → 200, existing DB value preserved (null = retain) | AC-3 |
| V-6 | Missing field in payload → 200, DB untouched | AC-3 |
| V-7 | Wrong secret → 401 | AC-8 |
| V-8 | Unknown restaurant_id → 404 | AC-9 |
| V-9 | Smart defaults applied on first POS push | AC-10 |
| V-10 | Update reflects on invoice PDF without re-login | AC-4 |
| V-11 | Update reflects in campaign variables without re-login | AC-5 |
| V-12 | /profile page shows data, no edit form, banner visible | AC-6 |
| V-13 | ₹ renders correctly in invoice PDF | AC-7 |
| V-14 | GET /pos/restaurants/{id}/export returns all fields | — |
| V-15 | Existing login (Ruby) still works (regression) | regression |

---

## 8. Code reuse map (don’t reinvent)

| Need | Reuse from |
|------|------------|
| Secret verification | `routers/pos_provision.py` — grep for `X-POS-Provision-Secret` verify logic |
| Profile field validators | `routers/auth.py:145` — `_PROFILE_VALIDATORS` dict |
| Bill settings keys list | `routers/auth.py:154` — `_BILL_SETTINGS_KEYS` set |
| MongoDB partial update pattern | `routers/auth.py:162` — `update_profile()` uses `$set` already |
| Look up user by restaurant_id | `routers/pos.py` — grep `restaurant_id` for existing pattern |

---

## 9. Files WILL NOT change in Phase 1 (do not touch)

| File | Reason |
|------|--------|
| `routers/auth.py` | Phase 3 only. `PUT /auth/profile` + `_sync_mygenie_profile_fields` stay alive until switch date |
| `routers/pos.py` | No changes — new router file instead |
| `services/invoice_generator.py` | No code change — it already reads from `users` correctly |
| `models/schemas.py` | No schema change — existing `users` structure is sufficient |
| `core/whatsapp*.py` | No change |

---

## 10. Regression gate for IMPLEMENTATION

```
Suites to run after every edit:
  tests/test_cr129_invoice_regression.py     → 13/13 (must stay green)
  tests/test_cr128_send_channel_resolution.py → 10/10 (must stay green)
  tests/test_cr118_provision.py               → 10/10 (must stay green)
  tests/test_synthetic_tenant_qa.py           → 14/14+1skip (must stay green)

S0 after every backend edit:
  GET /api/health
  POST /api/auth/login owner@ruby.com→200+token
  GET /api/customers → 200
```

---

## 11. Environment at session close

| Item | Value |
|------|-------|
| Branch | `main` @ `d74f750` |
| Backend | RUNNING pid 693 |
| Frontend | RUNNING pid 696 |
| MongoDB | Remote 52.66.232.149:27017/mygenie |
| `/api/health` | healthy |
| backend/.env keys | 32 (incl. POS_PROVISION_SECRET, CRM_TEST_OWNER_EMAIL/PASSWORD) |
| Platform secrets | JWT_SECRET ✅ MYGENIE_AUTHKEY_API_KEY ✅ AWS keys ✅ POS_PROVISION_SECRET ✅ |
| Test credentials | owner@ruby.com / *** (Ruby, r672) |
| `preprod.mygenie.online` | ✅ UP — HTTP:200 at session close |
| CR-118 | ✅ `cr118_qa_pass_deploy_pending` |
| CR-128 | ✅ `cr128_qa_pass_deploy_pending` |
| CR-129 | `cr129_intake_closed_planning_pending` |

---

## 12. Warnings and gotchas

| ⚠️ | Detail |
|-----|--------|
| `pos.py` is 3,770 lines | Never add CR-129 endpoints here. Use `routers/pos_profile.py` |
| `GET /auth/profile/logo/{user_id}` must NOT be removed | Some tenants’ `bill_logo_url` still points to this legacy path. Remove only after all tenants migrated to S3 URL |
| `_sync_mygenie_profile_fields` called in TWO places | auth.py:396 (login) AND auth.py:459 (mygenie-login). Remove both in E-6, Phase 3 only |
| `POS_PROVISION_SECRET` is in both platform secrets AND backend/.env | The .env copy is for pytest only. Both must stay in sync |
| Links fields | Check whether `einvoice_link`, `instagram_link`, `google_review_link`, `feedback_link` live at top-level on users doc or inside a sub-doc. Verify with `db.users.find_one` before coding |
| `restaurant_id` field on users doc | CR-118 provisioned users use this field. Existing tenants may have it as `pos_restaurant_id`. Verify lookup key before coding E-1 |
| ProfilePage.jsx imports | After removing Save/Upload buttons, check unused imports (Upload, Image, useRef) — remove to keep lint clean |
| Do NOT deploy CR-129 before CR-118 | E-1 endpoint looks up users by `restaurant_id`. Without CR-118 live, most restaurants won’t have this field set correctly |

---

## 13. Next agent — start here

1. Run pre-flight (§2 above)
2. Read in order:
   - `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` (governance)
   - `memory/crm/crm_roi_sprint/discovery/CR_129_POS_AS_SOURCE_OF_PROFILE_AND_BILL_SETTINGS_INTAKE.md`
   - This file
3. All decisions are locked — no open questions (see §3)
4. Produce `CR_129_IMPACT_ANALYSIS.md` — before/after for each of the 4 surfaces (pos_profile.py NEW, server.py +1 line, ProfilePage.jsx editable→readonly, auth.py Phase 3)
5. Produce `CR_129_IMPLEMENTATION_PLAN.md` — E-1 through E-8, edit-by-edit, verification matrix V-1–V-15
6. Present to owner for approval
7. On approval → Mode Transition Request READ-ONLY → WRITE → IMPLEMENTATION

*Code edits made this session: NONE*
*Mode: READ-ONLY held throughout*
