# HANDOVER — CR-129 Planning + Build

**Date**: 2026-12-06
**From**: INTAKE / QA agent (this session)
**Governance**: `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` — read this first, every session
**Status code**: `cr129_intake_closed_planning_pending`
**Branch**: `main` @ `c499511`
**Code edits made**: NONE — READ-ONLY session
**Mongo writes**: NONE
**Live sends**: NONE

---

## 1. What CR-129 is (one paragraph)

Today every restaurant can edit their business profile (name, address, GST, logo, bill settings) inside the CRM. CR-129 moves that ownership entirely to the POS system. POS sends all profile + bill settings data to CRM via a new `PUT /api/pos/restaurants/{restaurant_id}` endpoint. CRM stores it as a read-only copy used by invoices, campaigns and analytics. The CRM `/profile` page becomes view-only — no edit forms. The CRM `PUT /auth/profile` and logo-upload endpoints are removed on the agreed switch date.

---

## 2. Current code state — what exists today

| File | LOC | What it does today | CR-129 impact |
|------|-----|--------------------|---------------|
| `routers/auth.py` | 503 | `PUT /auth/profile` (line 162) + `POST /auth/profile/logo` (line 226) + `_sync_mygenie_profile_fields` (line 63) | New POS receiver endpoint added here **or** in `routers/pos_provision.py`. `_sync_mygenie_profile_fields` removed on switch date. Edit endpoints removed on switch date. |
| `routers/pos.py` | 3,770 | POS order ingestion, customer lookup, loyalty/wallet API | New `PUT /pos/restaurants/{id}` endpoint added here |
| `services/invoice_generator.py` | 822 | Reads 49+ fields from `users` doc (restaurant_name, bill_settings.*, gstin, address etc.) | No code change — just needs data to be correct in DB. Must have regression suite before any hotspot touches. |
| `frontend/src/pages/ProfilePage.jsx` | ~300 | Full edit form: name, phone, GSTIN, PAN, FSSAI, address, bill settings, logo upload | All `<Input onChange>` → `<Input readOnly>`. Remove Save buttons. Add "Managed in POS" banner. |

**Bill settings sub-document** (in `users` collection):
```
bill_settings: {
  invoice_prefix, header_color, accent_color, bill_logo_url,
  currency_symbol, footer_message, footer_contact, tagline,
  show_gstin, show_fssai, show_sac_code, sac_code,
  show_customer_gstin, show_amount_in_words, show_veg_dots,
  show_loyalty_section, date_format, terms_and_conditions,
  social_instagram, social_google_review
}
```
**Profile-level fields** (top-level in `users`):
```
restaurant_name, email, phone, gstin, legal_name, state,
address_line1, address_line2, city, pincode, fssai_license,
pan, vat_number, pos_id, pos_name
```

---

## 3. ⚠️ CRITICAL — missing regression suites (BLOCKER for any WRITE role)

All three hotspot files have **zero test suites** in `/app/backend/tests/`:

| File | Governance suite required | Status | Allowed fallback |
|------|--------------------------|--------|------------------|
| `routers/auth.py` | `test_synthetic_tenant_qa.py` + S0+S1 auth | **MISSING from main** (exists in commit `ad44fa4`, branch `15sep`) | Owner exception OR restore from git |
| `routers/pos.py` | `test_cr079_081_080.py` etc. | **Check if present** | |
| `services/invoice_generator.py` | S1 invoice (3 modes) | **NO suite exists** | Owner exception OR build E-0 suite |

**Per governance A9 / B7: touching a CRITICAL hotspot without its regression suite = BLOCKED.**
The first step of planning MUST be E-0 (rebuild/restore suites) OR get an explicit owner exception quoted in the session.

---

## 4. Build order (owner approved this session — do NOT wait for POS)

Owner decision: *"Build our side now. Don't wait for POS."*

```
Phase 1 — Build & test ourselves (zero POS dependency)
  E-0a  Restore test_synthetic_tenant_qa.py from git commit ad44fa4 to main
  E-0b  Build tests/test_cr129_invoice_regression.py (3 invoice modes)
  E-1   New endpoint: PUT /api/pos/restaurants/{restaurant_id} (shared secret)
          → validate (GSTIN/PAN/FSSAI/pincode/colors per existing _PROFILE_VALIDATORS)
          → apply smart defaults (see §5)
          → partial-merge into users doc (profile fields + bill_settings sub-doc)
          → 400 on bad values, 404 on unknown restaurant, 401 on wrong secret
  E-2   New endpoint: GET /api/pos/restaurants/{restaurant_id}/export
          → returns all current CRM-side data as JSON (for POS to import)
  E-3   Frontend: ProfilePage.jsx → view-only
          → all Input onChange → readOnly
          → remove Save buttons
          → add banner: "Your profile is managed in POS. Contact support to update."
          → keep all display fields

Phase 2 — After POS builds B1 (server-side profile-by-restaurant_id)
  E-4   Validation diff job: fetch from POS B1, diff vs CRM copy, report

Phase 3 — Switch date (owner sets the date after validation is clean)
  E-5   Remove _sync_mygenie_profile_fields from login
  E-6   Remove PUT /auth/profile (profile + bill_settings)
  E-7   Remove POST /auth/profile/logo (keep GET for legacy URLs)
  E-8   Remove temporary validation code
```

---

## 5. Smart defaults table (apply in E-1 when POS sends empty)

| Field | Default |
|-------|---------|
| `invoice_prefix` | First 2 letters of `restaurant_name` uppercased, else `INV` |
| `date_format` | `DD MMM YYYY` |
| `currency_symbol` | `₹` (not `Rs.` — verify PDF font renders ₹ in Planning) |
| All `show_*` flags | `true` |
| `header_color` | `#2B2B2B` |
| `accent_color` | `#F26B33` |
| `footer_contact` | value of `phone` field |
| All other fields | blank / unchanged |

---

## 6. Validation rules (re-use `_PROFILE_VALIDATORS` from auth.py:145)

| Field | Rule |
|-------|------|
| `gstin` | `^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$` |
| `pan` | `^[A-Z]{5}[0-9]{4}[A-Z]$` |
| `fssai_license` | `^[0-9]{14}$` |
| `pincode` | `^[1-9][0-9]{5}$` |
| `date_format` | one of `DD MMM YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY` |
| `header_color`, `accent_color` | `^#[0-9A-Fa-f]{6}$` |
| Blank | allowed for all — only reject if present AND invalid |

---

## 7. API contracts

### New: `PUT /api/pos/restaurants/{restaurant_id}` (CR-129, E-1)
```
Header: X-POS-Provision-Secret: <same secret as CR-118>
Body: partial JSON — any subset of profile + bill_settings fields
Response 200: { "updated": true, "user_id": "pos_0001_restaurant_123" }
Response 400: { "detail": "Invalid GSTIN: ...", "field": "gstin" }
Response 401: missing/wrong secret
Response 404: restaurant_id not found in users
```

### New: `GET /api/pos/restaurants/{restaurant_id}/export` (CR-129, E-2)
```
Header: X-POS-Provision-Secret: <same secret>
Response 200: { all profile + bill_settings fields for that restaurant_id }
```

### Modified on switch date (Phase 3): remove
```
DELETE: PUT  /api/auth/profile
DELETE: POST /api/auth/profile/logo
KEEP:   GET  /api/auth/profile/logo/{user_id}  (legacy URL support)
MODIFY: POST /api/auth/login  — remove _sync_mygenie_profile_fields call
```

---

## 8. Acceptance criteria

| # | Criterion |
|---|-----------|
| AC-1 | `PUT /pos/restaurants/{id}` with valid secret + valid fields → 200, fields updated in DB |
| AC-2 | Invalid GSTIN/PAN/FSSAI/pincode → 400 with field name in response |
| AC-3 | Blank fields → accepted (no overwrite if already set, or clear if explicitly blank — confirm in Planning) |
| AC-4 | POS update reflects on invoice PDF without re-login |
| AC-5 | POS update reflects in campaign variables without re-login |
| AC-6 | `/profile` frontend shows current data, no edit form, "Managed in POS" banner |
| AC-7 | ₹ renders correctly in invoice PDF (not □ or Rs.) |
| AC-8 | Wrong/missing secret → 401 |
| AC-9 | Unknown `restaurant_id` → 404 |
| AC-10 | Smart defaults applied when POS sends empty fields |

---

## 9. Environment state at session close

| Item | Value |
|------|-------|
| Branch | `main` @ `c499511` |
| Backend | RUNNING pid 192 |
| Frontend | RUNNING pid 212 |
| MongoDB | RUNNING (remote 52.66.232.149) |
| `/api/health` | healthy |
| backend/.env keys | 30 (all required vars set) |
| Platform secrets | JWT_SECRET ✅ MYGENIE_AUTHKEY_API_KEY ✅ AWS keys ✅ POS_PROVISION_SECRET ✅ |
| Test credentials | `memory/test_credentials.md` — owner@ruby.com / Qplazm@10 (Ruby, r672) |
| `preprod.mygenie.online` | ⚠️ HTTP timeout (TLS OK — investigate before any login test) |
| CR-118 status | `cr118_qa_partial_login_blocked_infra` — provision 9/9 PASS, login blocked by upstream |
| CR-129 status | `cr129_intake_closed_planning_pending` |

---

## 10. Owner decisions locked this session (verbatim)

- *"Build our side now. Don't wait for POS."* — CR-129 CRM endpoint can be built without POS being ready
- *"CR-118 must ship first"* — CR-129 depends on provisioning being live
- *"view only unless there a gap highlight"* — /profile is view-only; show banner
- *"s3 link will be provided by pos"* — CRM does not upload logo; POS sends S3 URL
- *"we will switch on specific date after importing data in POS and you can validate from API then we remove this"* — no premature removal of CRM edit paths
- *"currency symbol Rs is not correct symbol"* — use ₹
- *"DD MMM YYYY this will be default"* — date format default
- *"yes keep all on by default"* — all show_* flags default ON

---

## 11. ⚡ Next agent — start here

**Your role: PLANNING (READ-ONLY)**

```bash
# 1. Pre-flight
sudo supervisorctl status backend frontend
curl -s http://localhost:8001/api/health

# 2. Check preprod.mygenie.online (MUST do before any login test)
curl -s --max-time 8 https://preprod.mygenie.online/api/v1/auth/vendoremployee/login \
  -X POST -H "Content-Type: application/json" \
  -d '{"email":"owner@ruby.com","password":"Qplazm@10"}' \
  -w "\nHTTP:%{http_code}"

# 3. Read these in order
#    memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md   (governance)
#    memory/crm/crm_roi_sprint/discovery/CR_129_POS_AS_SOURCE_OF_PROFILE_AND_BILL_SETTINGS_INTAKE.md
#    memory/HANDOVER_2026-12-06_CR129_PLANNING_BUILD.md   (this file)
#    memory/HANDOVER_2026-12-05_CR118_IMPL_SESSION.md     (CR-118, predecessor)

# 4. Verify hotspot suites
ls /app/backend/tests/ | grep -i "auth\|invoice\|synthetic"
```

**Planning deliverables to produce:**
1. `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS.md` — before/after for every changed surface
2. `memory/crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md` — edit-by-edit E-0a through E-8, with verification matrix V-1..V-N mapped to ACs in §8 above
3. Regression plan: which suites cover which hotspot files, which need E-0 rebuild
4. Answer the ₹ font question (open: does WeasyPrint render ₹ in the current font?)
5. Confirm AC-3: blank fields — overwrite or preserve? (ask owner)

**Once owner approves the plan → switch to IMPLEMENTATION role (WRITE).**
Implementation must follow the Phase 1 → Phase 2 → Phase 3 build order in §4 above. Phase 1 is fully independent of POS.

---

## 12. Things to watch out for

| ⚠️ | Detail |
|----|--------|
| `routers/pos.py` is 3,770 lines | Adding E-1 endpoint here vs a new `routers/pos_profile.py` file — recommend new file to stay safe; decide in Planning |
| `_sync_mygenie_profile_fields` (auth.py:63) | Do NOT remove until Phase 3 switch date. Keep it running in Phase 1 and 2. |
| `PUT /auth/profile` | Do NOT remove until Phase 3. It still works as a manual fallback until switch date. |
| Blank field semantics | Today blank = keep existing. POS sending blank probably means "erase". Decide in Planning and lock with owner before coding. |
| `bill_logo_url` paths | Some tenants have `/api/auth/profile/logo/{user_id}` as their logo URL (old local storage). POS will send an S3 URL. Both must render. `GET /auth/profile/logo/{user_id}` must NOT be removed even in Phase 3. |
| `test_synthetic_tenant_qa.py` | Restore from `git show ad44fa4:backend/tests/test_synthetic_tenant_qa.py` before touching `auth.py`. |
| CR-118 is a hard prerequisite | `PUT /api/pos/restaurants/{restaurant_id}` looks up the user by `restaurant_id` in the `users` collection. CR-118 ensures every restaurant has a row there. Without CR-118 deployed, the endpoint returns 404 for most restaurants. |

---

*Code edits made this session: NONE*
*Unauthorized changes: NONE*
*Session roles: INTAKE (read) · QA (read) · DEPLOYMENT (env setup only)*
