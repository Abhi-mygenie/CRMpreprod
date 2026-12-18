# CR-129 — Impact Analysis v2 (all IA-gap rulings applied)

**CR:** CR-129 — POS as Source of Profile, Bill Settings & Links
**Role:** PLANNING (READ-ONLY) · **Date:** 2026-12-06 · **Branch:** main @ 98fe83e
**Supersedes:** `CR_129_IMPACT_ANALYSIS.md` (v1). Gap source: `CR_129_IA_VALIDATION.md` §3, §7, §8.
**Status:** `cr129_planning_plan_owner_approval_pending` · **Risk:** CRITICAL · **Code edits:** NONE · **Mongo writes:** NONE

---

## 1. Summary

- POS becomes the only writer of the restaurant profile, bill settings and the 4 campaign links.
- CRM keeps a read-only copy in `users`, with the same structure as today.
- The CRM `/profile` page becomes view-only. It is built and tested in Phase 1, but **only released on the switch date**.

## 2. Locked rules (v1 + rulings)

| # | Rule |
|---|---|
| R-1 | AC-3: a non-empty value overwrites. `""`, whitespace-only, `null` and a missing key all preserve. Nothing is ever cleared. |
| R-2 | Lookup is `{"pos_id", "restaurant_id"}`. `pos_id` comes from the query param `?pos_id=` (default `"0001"`). |
| R-3 | `pos_id` and `restaurant_id` in the body are **ignored** and returned in `ignored_fields`. |
| R-4 | Writable top-level fields: `restaurant_name, email, phone, gstin, legal_name, state, address_line1, address_line2, city, pincode, fssai_license, pan, vat_number, pos_name, einvoice_link, instagram_link, google_review_link, feedback_link`. Writable `bill_settings.*` = `_BILL_SETTINGS_KEYS` (auth.py:153, 20 keys). |
| R-5 | Validation and normalising: strings are stripped; `gstin`/`pan` are uppercased before the regex (`_PROFILE_VALIDATORS` auth.py:145); `email` must be a valid email; `header_color`/`accent_color` must match `#RRGGBB`; `date_format` must be one of {DD MMM YYYY, DD/MM/YYYY, MM/DD/YYYY, YYYY-MM-DD}; `show_*` must be a real bool; `bill_logo_url` must start with `https://`; any other string field must be a str. |
| R-6 | Errors return 400 `detail={"message","field"}`. A rejected field is logged with `logger.warning` (field name only, never the value). |
| R-7 | Unknown keys are dropped and returned as `ignored_fields`. A body with no writable non-empty value returns 200 `updated:false` with no DB write. |
| R-8 | Smart defaults: merge the payload first, then fill only keys still empty in DB and payload: `date_format`=DD MMM YYYY, `currency_symbol`=₹, 7×`show_*`=true, `header_color`=#2B2B2B, `accent_color`=#F26B33, `footer_contact`=phone after the merge (if non-empty). `invoice_prefix` is **not** saved. |
| R-9 | Audit: every write also sets `profile_updated_by="pos"` and `profile_updated_at` (UTC ISO). |
| R-10 | Export is single + bulk, with an explicit allowlist (R-4 fields + `pos_id`, `restaurant_id` + allowlisted `bill_settings`). It never returns `api_key`, `password_hash`, `mygenie_token` or `meta_*`. A Mongo projection enforces this. |
| R-11 | Currency `₹` everywhere: invoice fallback, ProfilePage default/options, and a one-time fix script for tenants with `"Rs."`. |
| R-12 | Logo URL is used as-is. Legacy `GET /auth/profile/logo/{user_id}` (auth.py:263) stays. |
| R-13 | Q3 HOLD: the view-only UI sits behind a frontend build flag `REACT_APP_PROFILE_MANAGED_IN_POS` (`false` until the switch date). |

## 3. Surfaces — before / after

| # | Surface | Before | After | Phase | Risk |
|---|---|---|---|---|---|
| A | `backend/routers/pos_profile.py` **NEW** | No way for POS to push or pull a profile | `PUT /api/pos/restaurants/{rid}`, `GET /api/pos/restaurants/{rid}/export`, `GET /api/pos/restaurants/export` | 1 | MEDIUM |
| B | `backend/server.py` (252) | — | +1 import (:17) and +1 include (after :211) | 1 | LOW |
| C | `backend/services/invoice_generator.py` (822, HOTSPOT) | `cs = bs.get("currency_symbol", "Rs.")` :214, :455 | `cs = bs.get("currency_symbol") or "₹"` | 1 | MEDIUM (regression suite present) |
| D | `frontend/src/pages/ProfilePage.jsx` (326) — currency | options `["Rs.","₹","INR"]` :36; default `"Rs."` :43 | options `["₹","INR"]`; default `"₹"` | 1 | LOW |
| E | `backend/migrations/cr129_fix_currency_symbol.py` **NEW** | 4 UAT tenants (689, 523, 634, 665) store `"Rs."` | `--dry-run` (default) lists them; `--apply` sets `₹`. Run needs owner approval each time. | 1 (run with release) | MEDIUM (DB write) |
| F | ProfilePage.jsx — view-only | Fully editable | With flag `true`: banner, 2 `<fieldset disabled>` wrappers, Save/Upload hidden. With flag `false`: unchanged. | 1 build / switch-date release | MEDIUM |
| G | `frontend/.env` | — | add `REACT_APP_PROFILE_MANAGED_IN_POS=false` | 1 | LOW |
| H | `backend/migrations/cr129_validate_pos_crm_diff.py` **NEW** | — | Read-only diff POS B1 ↔ CRM | 2 (BLOCKED: POS B1 contract) | LOW |
| I | `backend/routers/auth.py` (503, HOTSPOT) — login sync | `_sync_mygenie_profile_fields` def :63-101, calls :396, :459 | removed | 3a switch date | HIGH |
| J | auth.py — CRM edit endpoints | `PUT /profile` :162-221, `POST /profile/logo` :226-260 | removed. Keep `_PROFILE_VALIDATORS`/`_BILL_SETTINGS_KEYS` (imported by pos_profile) and the legacy logo GET. | 3b after clean validation | HIGH |
| K | ProfilePage.jsx — cleanup | flag + dead edit handlers | permanently view-only, flag + handlers removed | 3b | LOW |

**WILL NOT change (any phase):** `routers/pos.py`, `models/schemas.py`, `core/*`, `routers/customers.py`, `routers/campaigns.py` (they already read links/profile from `users` on every send), loyalty settings, API-key regenerate.

## 4. Data flow after CR-129

```
POS edit screen ──PUT /api/pos/restaurants/{rid}?pos_id=0001──▶ pos_profile.py
   (X-POS-Provision-Secret)            validate → normalise → $set non-empty (+defaults, +audit)
                                                     │
                                              users doc (Mongo)
                                                     │
        ┌───────────────┬────────────────┬───────────┴──────────┐
  invoice_generator   campaigns.py:370  customers.py:1027   /auth/me → /profile (view-only)
```

## 5. Owner choices made in this plan (confirm with plan approval)

| # | Choice | Why |
|---|---|---|
| P-1 | `pos_id` is passed as a query param, default `"0001"` | No change to the CR-118 header contract. Works for MyGenie today. |
| P-2 | Identity fields in the body are ignored (not 400) | POS can send its full record safely |
| P-3 | Q3 HOLD done through a frontend build flag | The code ships now and is tested in preview with the flag on. Release = flip the flag + redeploy on the switch date. |
| P-4 | The 4 links are **not shown** on `/profile` in Phase 1 | Showing them needs `/auth/me` + `UserResponse` changes (auth.py/schemas, HOTSPOT). Can be added later as a small follow-up if wanted. |
| P-5 | E-0 tests use a **synthetic tenant** provisioned through CR-118 (rid `99929`), never Ruby | No change to the real tenant's profile |

## 6. Dependencies

- CR-118 must be live in production before Phase 1 goes live.
- POS B1 endpoint is needed for Phase 2.
- Switch date is needed for Phase 3a and the view-only release.
- F-1 (hard-coded test password) and the secret-header log mask are separate items.
