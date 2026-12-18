# CR-129 — Impact Analysis
**CR:** CR-129 — POS as Source of Profile & Bill Settings
**Role:** PLANNING (READ-ONLY)
**Date:** 2026-12-06
**Author:** Planning agent
**Status:** `cr129_impact_analysis_complete — awaiting owner approval`
**Branch:** main @ 70c4aac
**Code edits made:** NONE

---

## 1. One-line summary

POS becomes the sole writer of restaurant profile and bill settings.
CRM keeps a read-only MongoDB copy. The CRM `/profile` page becomes view-only.

---

## 2. Decisions locked (do not re-ask)

| # | Decision | Value |
|---|----------|-------|
| D-1 | POS is sole writer of profile + bill_settings | Yes |
| D-2 | CRM keeps read-only MongoDB copy | Yes — invoices, campaigns, analytics read from it |
| D-3 | AC-3: null / blank / missing → preserve; non-empty → overwrite | Locked |
| D-4 | `/profile` page → view-only with "Managed in POS" banner | Yes |
| D-5 | New router file `pos_profile.py`, not inside `pos.py` | Yes — pos.py is 3,770 lines |
| D-6 | Phase 1 is POS-independent — build now | Yes |
| D-7 | `email`, `pos_id`, `pos_name` includable by POS in E-1 | Yes (owner confirmed 2026-12-06) |
| D-8 | Links fields (`einvoice_link` etc.) | Pending POS brief — excluded from Phase 1. POS team briefed, will provide updated docs |
| D-9 | Same `POS_PROVISION_SECRET` as CR-118 | Yes |
| D-10 | `PUT /auth/profile` + `_sync_mygenie_profile_fields` removed in Phase 3 only | Yes |

---

## 3. Files WILL change — Phase 1

| File | Change type | Lines today | Risk |
|------|-------------|-------------|------|
| `backend/routers/pos_profile.py` | **NEW** | 0 | MEDIUM |
| `backend/server.py` | +2 lines (import + include_router) | 252 | LOW |
| `frontend/src/pages/ProfilePage.jsx` | Edit — remove save/upload, add banner | 326 | MEDIUM |

## 4. Files WILL NOT change — Phase 1

| File | Reason |
|------|--------|
| `backend/routers/auth.py` | Phase 3 only. `PUT /auth/profile` + `_sync_mygenie_profile_fields` stay alive until switch date |
| `backend/routers/pos.py` | No changes — 3,770 lines, too risky |
| `backend/services/invoice_generator.py` | Already reads from `users` doc correctly — no change needed |
| `backend/models/schemas.py` | No schema change — existing `users` structure is sufficient |
| `backend/core/*.py` | No change |

---

## 5. Surface-by-surface impact (before / after)

---

### Surface A — NEW `backend/routers/pos_profile.py`

**Before:** Does not exist. No endpoint for POS to push profile data to CRM.

**After:** Two endpoints authenticated via `X-POS-Provision-Secret` header:

#### A-1: `PUT /api/pos/restaurants/{restaurant_id}`

```
Request:
  Header: X-POS-Provision-Secret: <POS_PROVISION_SECRET>
  Path:   restaurant_id (string, required)
  Body:   partial JSON — any subset of fields below

Top-level fields POS can send:
  restaurant_name, email, phone, pos_id, pos_name,
  gstin, legal_name, state,
  address_line1, address_line2, city, pincode,
  fssai_license, pan, vat_number

bill_settings sub-doc fields (sent nested under "bill_settings" key):
  invoice_prefix, date_format, currency_symbol, bill_logo_url,
  header_color, accent_color, tagline,
  footer_message, footer_contact, terms_and_conditions,
  show_gstin, show_fssai, show_sac_code, sac_code,
  show_customer_gstin, show_amount_in_words, show_veg_dots,
  show_loyalty_section, social_instagram, social_google_review

[Links fields — pending POS brief. Will be added when POS team delivers updated docs.]

Responses:
  200: { "updated": true, "user_id": "pos_0001_restaurant_672" }
  400: { "detail": "Invalid GSTIN: ...", "field": "gstin" }
  401: missing or wrong secret
  404: restaurant_id not found in users collection
```

**Logic flow:**
```
1. Verify X-POS-Provision-Secret
   → reuse secret-check pattern from pos_provision.py
   → 401 if missing or wrong

2. db.users.find_one({"restaurant_id": restaurant_id})
   → 404 if not found

3. Validate non-empty fields:
   Reuse _PROFILE_VALIDATORS from auth.py:145
     (gstin, pincode, fssai_license, pan)
   New validators added in pos_profile.py:
     header_color / accent_color → ^#[0-9A-Fa-f]{6}$
     date_format → must be in {"DD MMM YYYY","DD/MM/YYYY","MM/DD/YYYY"}
   Rule: skip validation entirely when value is None, "", or field not sent

4. Apply smart defaults (only if field not already set in DB):
   See defaults table §6 below

5. Build $set dict:
   Top-level: for k,v in payload if k in ALLOWED_FIELDS and v not None and v != ""
   bill_settings sub-doc: for k,v in payload.get("bill_settings",{}) if v not None and v != ""
     → update as "bill_settings.{k}" in $set (dot-notation, partial merge, no wipe)

6. db.users.update_one({"restaurant_id": restaurant_id}, {"$set": set_dict})

7. Return 200 {"updated": true, "user_id": user["id"]}
```

#### A-2: `GET /api/pos/restaurants/{restaurant_id}/export`

```
Request:
  Header: X-POS-Provision-Secret: <POS_PROVISION_SECRET>
  Path:   restaurant_id

Response 200: all current profile + bill_settings fields from users doc
Response 401: wrong/missing secret
Response 404: restaurant_id not found
```

---

### Surface B — `backend/server.py` (+2 lines)

**Before (line 211):**
```python
api_router.include_router(pos_provision.router)  # CR-118
```

**After:**
```python
api_router.include_router(pos_provision.router)  # CR-118
from routers import pos_profile                  # CR-129
api_router.include_router(pos_profile.router)    # CR-129
```

That is the complete change. No other lines touched.

**Route result:**
- `PUT  /api/pos/restaurants/{restaurant_id}`         → pos_profile.py
- `GET  /api/pos/restaurants/{restaurant_id}/export`  → pos_profile.py
- `POST /api/pos/restaurants/provision`               → pos_provision.py (unchanged)

No route conflicts — `/provision` is a static segment, `/{restaurant_id}` is dynamic, FastAPI resolves static before dynamic.

---

### Surface C — `frontend/src/pages/ProfilePage.jsx` (326 → ~290 lines)

**Before:** Full edit form — inputs with `onChange`, save buttons, logo upload.

**After:** View-only display — same layout, same data, no editing.

#### Exact removals (line references current code):

| Lines | What | Action |
|-------|------|--------|
| 82 | `const [savingProfile, setSavingProfile] = useState(false)` | Remove |
| 83 | `const [savingBill, setSavingBill] = useState(false)` | Remove |
| 84 | `const [uploadingLogo, setUploadingLogo] = useState(false)` | Remove |
| 85 | `const logoInputRef = useRef(null)` | Remove |
| 109–131 | `validateField()`, `handleGstinBlur()` | Remove |
| 133–148 | `handleSaveProfile()` | Remove |
| 149–165 | `handleSaveBillSettings()` | Remove |
| 166–179 | `handleLogoUpload()` | Remove |
| 225–227 | `<Button onClick={handleSaveProfile}>Save Profile</Button>` | Remove |
| 250–253 | `<input ref=.../><Button>Upload Image</Button>` | Remove |
| 318–320 | `<Button onClick={handleSaveBillSettings}>Save Bill Settings</Button>` | Remove |

#### Exact changes to remaining inputs:

| Element | Before | After |
|---------|--------|-------|
| All `<Input onChange=...>` (phone, gstin, legal_name, state, address_line1/2, city, pincode, fssai_license, pan, vat_number, invoice_prefix, tagline, footer_message, footer_contact, terms, bill_logo_url, header_color, accent_color, social_instagram, social_google_review) | `onChange={(e) => set(...)}` | Remove `onChange`. Add `readOnly` prop. |
| `<input type="color" onChange=...>` (header/accent color pickers) | editable color picker | Remove entirely (no read-only color input needed — text Input already shows value) |
| All `<ToggleRow onChange=...>` (7 toggles) | `onChange={(v) => setB(...)}` | Change to `onChange={() => {}}` + add `disabled` prop to underlying Switch |
| `<Select onValueChange=...>` (currency_symbol, date_format) | editable dropdown | Change to `<Input value={...} readOnly className="...bg-gray-50"/>` |
| `onBlur={handleGstinBlur}` on GSTIN input | auto-derives state | Remove `onBlur` |

#### Addition — banner at top of form:

```jsx
{/* CR-129: profile is now managed in POS */}
<div
  className="flex items-center gap-2 px-4 py-3 mb-4 rounded-xl bg-amber-50 border border-amber-200"
  data-testid="pos-managed-banner"
>
  <span className="text-sm text-amber-800 font-medium">
    Your profile is managed in POS. Contact support to update.
  </span>
</div>
```

#### Unused imports to remove after edits:

```jsx
// Remove: Upload, Image, useRef (logoInputRef gone)
// Keep:   useState (still used for profile/bs state display), useEffect, all UI components
```

#### What stays exactly as-is:

- All `<Label>` elements
- All `<Input value={...}>` display (just becomes read-only)
- All `<Switch checked={...}>` display (just becomes disabled)
- All `<Card>`, `<CardContent>`, section headers, layout
- All `data-testid` attributes
- `useEffect` that populates state from `user`
- `api`, `useAuth`, `refreshUser` (still needed for display)

---

### Surface D — Phase 2: `backend/migrations/cr129_validate_pos_crm_diff.py` (NEW script)

**When:** After POS builds their B1 endpoint (server-side profile-by-restaurant_id).
**What:** Fetches profile from POS, diffs against CRM copy field-by-field, reports mismatches.
**Impact:** Zero production code change — ops script only, run manually.

---

### Surface E — Phase 3: `backend/routers/auth.py` (switch date)

**E-6 — Remove `_sync_mygenie_profile_fields` calls:**

| Location | Line | Before | After |
|----------|------|--------|-------|
| `mygenie_login()` | 396 | `await _sync_mygenie_profile_fields(...)` | Remove call |
| `mygenie_login()` | 459 | `await _sync_mygenie_profile_fields(...)` | Remove call |
| Function body | 63–101 | Full function | Remove body, keep stub comment |

**E-7 — Remove CRM-side edit endpoints:**

| Endpoint | Line | Action |
|----------|------|--------|
| `PUT /auth/profile` | 162 | Remove entirely |
| `POST /auth/profile/logo` | 226 | Remove entirely |
| `GET /auth/profile/logo/{user_id}` | 263 | **KEEP** — legacy logo URLs still point here |

---

## 6. Smart defaults table (E-1 — apply only if field not already in DB)

| Field | Default value |
|-------|---------------|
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
| All other fields | blank / no default — only written if POS sends non-empty |

---

## 7. Verification matrix (V-1 to V-15)

| V-# | Test | Passes when | Maps to AC |
|-----|------|-------------|------------|
| V-1 | `PUT /pos/restaurants/{id}` valid fields → 200 | DB updated, response `updated:true` | AC-1 |
| V-2 | Invalid GSTIN sent → 400 | Response has `field: "gstin"` | AC-2 |
| V-3 | Invalid color `#GGG` sent → 400 | Response has `field: "header_color"` | AC-2 |
| V-4 | Blank `""` field → 200 | Existing DB value unchanged | AC-3 |
| V-5 | `null` field → 200 | Existing DB value unchanged | AC-3 |
| V-6 | Field not in payload → 200 | DB untouched for that field | AC-3 |
| V-7 | Wrong secret → 401 | `{"detail": "Unauthorized"}` | AC-8 |
| V-8 | Missing secret header → 401 | 401 | AC-8 |
| V-9 | Unknown `restaurant_id` → 404 | `{"detail": "Restaurant not found"}` | AC-9 |
| V-10 | Smart defaults applied on first push | Fields set in DB where previously null | AC-10 |
| V-11 | POS updates `restaurant_name` → next invoice shows new name | Render invoice after update — no re-login | AC-4 |
| V-12 | POS updates `footer_message` → invoice shows new value | Same as V-11 | AC-4 |
| V-13 | POS updates `currency_symbol: "₹"` → invoice PDF shows ₹ | WeasyPrint renders ₹ correctly | AC-7 |
| V-14 | `GET /pos/restaurants/{id}/export` → returns all fields | JSON with profile + bill_settings | — |
| V-15 | `GET /api/auth/me` for Ruby still works (regression) | 200 + correct user data | regression |
| V-16 | `/profile` page shows data, no Save buttons, banner visible | UI screenshot | AC-6 |

---

## 8. Regression suites — gate for IMPLEMENTATION

Must stay green after every edit:

```
tests/test_cr129_invoice_regression.py    → 13/13
tests/test_cr118_provision.py             → 10/10  (new endpoint uses same secret)
tests/test_cr128_send_channel_resolution  → 10/10
tests/test_synthetic_tenant_qa.py         → 14/14 + 1 skip
```

S0 after every backend edit:
```bash
curl -s http://localhost:8001/api/health
curl -s -X POST http://localhost:8001/api/auth/mygenie-login \
  -H "Content-Type: application/json" \
  -d '{"email":"owner@ruby.com","password":"***"}' | python3 -c "import sys,json;d=json.load(sys.stdin);print('token OK' if d.get('access_token') else 'FAIL')"
```

---

## 9. Risk assessment

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| Route conflict `/{restaurant_id}` vs `/provision` | Low | FastAPI resolves static (`/provision`) before dynamic — confirmed by pattern in pos_provision.py |
| POS sending `email` / `pos_id` breaks login | Medium | These fields are accepted per D-7. Recommend POS only send these on explicit restaurant re-link. Document in POS brief. |
| `bill_settings` dot-notation partial merge wipes existing keys | Low | Use `"bill_settings.{k}"` in $set, not full sub-doc replace |
| ProfilePage removing `useRef` breaks other refs | None | `logoInputRef` is the only ref in this file |
| Phase 3 removing `_sync_mygenie_profile_fields` breaks login | None — Phase 3 only after validation | Phase 2 diff script confirms data parity before removal |

---

## 10. Open item (not a blocker for Phase 1)

| Item | Status |
|------|--------|
| Links fields (`einvoice_link`, `instagram_link`, `google_review_link`, `feedback_link`) | POS team briefed. Will be added to E-1 field list when POS delivers updated docs/decisions. Phase 1 proceeds without them. |
| CR-118 deployed to production | Required before E-1 goes live. E-1 looks up users by `restaurant_id` which CR-118 provisions. Phase 1 can be built and tested in preview without CR-118 in production. |

---

## 11. Output block (governance A8 / R2)

```
PLANNING OUTPUT
Role: PLANNING       Mode: READ-ONLY held: YES
CR: CR-129           Status: cr129_impact_analysis_complete
Code edits made: NONE
Mongo writes: NONE
Regression plan:
  tests/test_cr129_invoice_regression.py (hotspot: invoice_generator.py — no Phase 1 change)
  tests/test_cr118_provision.py (hotspot: same secret reused)
  tests/test_synthetic_tenant_qa.py (S0 + login regression)
Suites missing for Phase 1 hotspots:
  pos_profile.py (NEW) — no suite exists yet.
  Must include E-0: build test_cr129_pos_profile.py as first step of IMPLEMENTATION
  ProfilePage.jsx — no frontend test exists (no frontend test framework in project — owner exception)
Prereqs for IMPLEMENTATION:
  1. Owner approves this IA
  2. POS_PROVISION_SECRET in backend/.env (prior agent added to platform secrets — verify local .env)
  3. CRM_TEST_OWNER_EMAIL / CRM_TEST_OWNER_PASSWORD in backend/.env (prior agent added)
  4. Mode Transition Request READ-ONLY → WRITE approved by owner
```

---

*Code edits made this session: NONE*
*Mode: READ-ONLY held throughout*
