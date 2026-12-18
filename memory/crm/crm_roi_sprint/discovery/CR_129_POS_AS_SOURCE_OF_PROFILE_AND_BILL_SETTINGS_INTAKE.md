# CR-129 — POS becomes the only source of restaurant profile, bill settings and links; `/profile` view-only

**Status:** `cr129_intake_closed_planning_pending` (INTAKE 2026-12-05, READ-ONLY, no code/data) · **Priority:** P1 · **Risk:** CRITICAL (Part C: `routers/auth.py`, `routers/pos.py`, `services/invoice_generator.py` + schema/API contract change) · **Blast radius:** LARGE (all tenants: invoices, campaigns, `/profile`)
**Source:** INV-015 / INV-016 · **Depends on:** CR-118 (provisioning) · **Duplicate check:** DISTINCT (CR-014 built today's copy-on-login + CRM edit; no CR moves ownership to POS) · **POS brief:** `handoff/CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md`

## Today (INV-015)
Login copies POS profile into `users` (`restaurant_name`, `email` overwritten; `phone`, `gstin`, `state`, `address_line1`, `fssai_license`, `vat_number` fill-if-empty via `_sync_mygenie_profile_fields` auth.py:63). CRM edits via `PUT /auth/profile` (+ `bill_settings`) and `POST /auth/profile/logo` (S3). ~75 read sites (invoice_generator, campaigns, customers, analytics, pos) read from `users`.

## Owner rulings (locked 2026-12-05)
- POS provides **all** data: business details (incl. state), bill settings, currency, links, logo (S3 URL by POS).
- `/profile` **fully view-only**; no CRM override.
- CRM keeps a **read-only copy** written only by POS (needed by invoices/campaigns/schedulers with no session).
- Defaults when POS sends empty: prefix = first 2 letters of name (upper) else `INV` · date format `DD MMM YYYY` · currency **`₹`** (replace `Rs.`; verify PDF font renders ₹) · all show_* switches ON · header `#2B2B2B` · accent `#F26B33` · footer_contact = phone · others blank.
- Switch on a fixed date after data import into POS + CRM validation via API.
- Validation rules shared with POS (below); CRM also validates incoming and logs bad values.
- Loyalty settings and API-key regenerate stay CRM-editable (out of scope).

## Fields POS must send
- Business: restaurant_name, email, phone, gstin, legal_name, state, address_line1, address_line2, city, pincode, fssai_license, pan, vat_number, pos_id, pos_name.
- Bill settings: bill_logo_url, invoice_prefix, date_format, currency_symbol, show_gstin, show_fssai, show_sac_code, sac_code, show_customer_gstin, show_amount_in_words, show_veg_dots, show_loyalty_section, header_color, accent_color, tagline, footer_message, footer_contact, terms_and_conditions, social_instagram, social_google_review.
- Campaign links: einvoice_link, instagram_link, google_review_link, feedback_link.

## Validation rules (current `_PROFILE_VALIDATORS`, auth.py:145; blank allowed, uppercase)
| Field | Regex | Example |
|---|---|---|
| GSTIN | `^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$` | 29ABCDE1234F1Z5 |
| PAN | `^[A-Z]{5}[0-9]{4}[A-Z]$` | ABCDE1234F |
| FSSAI | `^[0-9]{14}$` | 12345678901234 |
| Pincode | `^[1-9][0-9]{5}$` | 560001 |
| date_format | one of `DD MMM YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY` | |
| colors | `#RRGGBB` | |

## Plan (3 steps)
**Step 1 — Before switch**
- `PUT /api/pos/restaurants/{restaurant_id}` (shared secret) — partial update of the fields above into the read-only copy; validate; CRM copies logo from POS S3 URL (or uses as-is — Planning).
- CRM export (CSV/JSON per `restaurant_id`) of CRM-only data: legal_name, address_line2, city, pincode, pan, all bill_settings, links, current logo S3 URL → POS imports.
- Temporary validation job: for each restaurant, fetch POS profile (needs **POS server-side profile-by-restaurant_id endpoint**) and diff vs CRM → report matched/differs/missing. Repeat until clean.

**Step 2 — Switch date**
- POS sends all fields; CRM defaults applied for empties; login stops `_sync_mygenie_profile_fields` (verify password with POS only).

**Step 3 — After clean validation**
- Remove `PUT /auth/profile` profile+bill_settings edits and `POST /auth/profile/logo`; `/profile` view-only with "Managed in POS".
- Remove temporary validation code.

## Acceptance
- POS update reflects on `/profile`, invoice PDF and campaign messages without login.
- Invalid GSTIN/PAN/FSSAI/pincode from POS rejected (400) and logged.
- Empty fields render agreed defaults (₹ shows correctly on PDF).
- `/profile` has no editable profile/bill field; edit endpoints gone.
- Validation report clean for all restaurants before switch.

## Owner rulings log (2026-12-05, verbatim excerpts)
- "settings which can be moved to POS not everythg one in profile" → then "summarize pos will provide what ever data is needed"
- "DD MMM YYYY this will be default" · "yes keep all on by default" · "currency symbol Rs is not correct sysmbol" (→ ₹)
- "view only unless there a gap highlight" · "s3 link will be provided by pos" · "we will swicth on spefic date aftrr importing data in POS and u can validate from API then we remove thsi" · "POS will send" (state)

## Prereqs for Planning
- POS endpoint B1 (profile by restaurant_id, server-side) — needed for validation step.
- Regression net: `auth.py`, `pos.py`, `invoice_generator.py` are CRITICAL hotspots; no auth/invoice suites found in `/app/backend/tests` → E-0 rebuild or owner exception.
- PDF font must render ₹ (verify in Planning).
- CR-118 must ship first.

```text
Intake complete: CR-129 REGISTERED
Classification: CR (feature / data ownership + API contract) · Severity: P1 · Risk: CRITICAL · Blast radius: LARGE
Duplicate check: DISTINCT (RELATED CR-014, CR-118)
Mode: READ-ONLY held: YES · Code edits made: NONE
Prereqs for next role: CR-118 planned first · POS B1 · regression suites (E-0) · ₹ font check
Next: PLANNING after CR-118 planning, on owner go-ahead
INTAKE GATE: CLOSED 2026-12-05 (owner: "close intake")
```

---

## Clarifications locked 2026-12-06 (owner session)

### AC-3 — Partial update / preserve on blank ✅ LOCKED
POS sends partial payloads. CRM uses MongoDB `$set` with only non-empty fields from POS payload.
- POS sends non-empty value → CRM overwrites ✅
- POS sends `""` (blank) or omits field → CRM preserves existing DB value ✅
- POS sends `null` → CRM clears the field ✅
Implementation: iterate payload, skip `None`/`""`, `$set` only non-empty.

### Storage architecture ✅ CONFIRMED
CRM keeps its own MongoDB copy of all profile + bill_settings fields. Required for invoices, campaigns, schedulers, analytics — all read from CRM DB without POS involvement. `users` collection structure unchanged. Only the writer changes (CRM form → POS push).

### POS overwrites any field ✅ CONFIRMED
All profile + bill_settings fields are writable by POS via `PUT /api/pos/restaurants/{id}`. No CRM-side field lock. Exception: loyalty settings + api_key (explicitly out of scope).

### ₹ font ✅ PRE-VERIFIED (not a blocker)
WeasyPrint renders `₹` correctly. Tested 2026-12-06. AC-7 closed. No font work needed.

### Regression suites ✅ UNBLOCKED (2026-12-06 REGRESSION session)
- `test_synthetic_tenant_qa.py` — restored to main (14/14 PASS)
- `test_cr129_invoice_regression.py` — built new (13/13 PASS)
E-0 prerequisite fulfilled. CRITICAL hotspot regression net now exists.

### Test credentials ✅ LOCKED
`CRM_TEST_OWNER_EMAIL=owner@ruby.com` / `CRM_TEST_OWNER_PASSWORD=***` (Ruby, r672).

### Updated prereqs for Planning
~~E-0 regression suites~~ ✅ Done · ~~₹ font check~~ ✅ Done · AC-3 ✅ Locked
Remaining: CR-118 deployed (hard dep) · POS B1 endpoint (Phase 2 only, not blocking Phase 1)

```text
Status: cr129_intake_closed_planning_pending (unchanged)
Updated: 2026-12-06
All Phase 1 planning prereqs MET → PLANNING can start immediately
```

### AC-3 FINAL UPDATE — 2026-12-06 (null also preserves)
Previous entry said "null → clear". Owner ruled: **null also retains previous value**.
Complete rule (non-destructive update):
- Non-empty value → overwrite
- `""` → preserve
- field not sent → preserve  
- `null` → preserve
Implementation guard: `if value is not None and value != "": include in $set`
No "clear" operation exists in CR-129 Phase 1 scope.

### IA-validation rulings — 2026-12-06 (see `../planning/CR_129_IA_VALIDATION.md` §7)
- Links in Phase 1: YES · Lookup `(pos_id, restaurant_id)`, pos_id default `0001`, pos_id/restaurant_id not updatable: YES · ₹ fallback + fix 4 `Rs.` docs: YES · date formats = 4 incl. `YYYY-MM-DD`: OK · bulk export: YES
- Q3 RULED HOLD: view-only `/profile` built/tested in Phase 1, released only on switch date

### IA CLOSED — 2026-12-06
All 18 IA gaps + 6 owner questions ruled (see `../planning/CR_129_IA_VALIDATION.md` §7–§8). Status `cr129_ia_closed_planning_pending`.
