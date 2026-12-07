# CR-129 — Implementation Plan (line by line)

**CR:** CR-129 · **Role:** PLANNING (READ-ONLY) · **Date:** 2026-12-06 · **Branch:** main @ 98fe83e
**Inputs:** `CR_129_IMPACT_ANALYSIS_v2.md` (rules R-1…R-13, choices P-1…P-5) · `CR_129_IA_VALIDATION.md` §7–§8
**Status:** `cr129_phase1_impl_complete_qa_pending` (Phase 1 implemented 2026-12-07 — see DECISIONS_LOG) · ~~Status: cr129_planning_plan_owner_approval_pending~~
**Code marker:** every edit carries `# CR-129:` / `// CR-129:`

> Line refs were checked against live code on 2026-12-06. IMPLEMENTATION must re-check them before each edit (A8 R3).

---

## 0. Order and release map

| Step | File | Phase | Ships |
|---|---|---|---|
| E-0 | `backend/tests/test_cr129_pos_profile.py` NEW | 1 | with Phase 1 |
| E-1 | `backend/routers/pos_profile.py` NEW — PUT | 1 | Phase 1 release |
| E-2 | same file — single + bulk export | 1 | Phase 1 release |
| E-3 | `backend/server.py` | 1 | Phase 1 release |
| E-4 | `backend/services/invoice_generator.py` (HOTSPOT) | 1 | Phase 1 release |
| E-5 | `frontend/src/pages/ProfilePage.jsx` — ₹ | 1 | Phase 1 release |
| E-6 | `backend/migrations/cr129_fix_currency_symbol.py` NEW | 1 | run right after the Phase 1 deploy (owner OK per run) |
| E-7 | ProfilePage.jsx — view-only behind flag + `frontend/.env` key | 1 build | flag `false` at Phase 1; flip to `true` on switch date |
| E-8 | `backend/migrations/cr129_validate_pos_crm_diff.py` NEW | 2 | **BLOCKED** on POS B1 contract |
| E-9 | `backend/routers/auth.py` — remove login sync; flip flag | 3a switch date | switch-date release |
| E-10 | auth.py — remove edit endpoints; ProfilePage cleanup | 3b after clean diff | final release |
| E-11 | retire E-8 script | 3b | — |

Pre-req for any Phase 1 release: CR-118 live in production.

---

## E-0 — NEW `backend/tests/test_cr129_pos_profile.py` (write first)

- **Pattern:** copy the `test_cr118_provision.py` header: `load_dotenv`, `_base()` (frontend `.env` fallback, `/api` suffix), `SECRET = os.environ["POS_PROVISION_SECRET"]`.
- **Credentials:** never hard-code a password (F-1).
- **Fixture:** a module-scoped synthetic tenant. Call `POST {BASE}/pos/restaurants/provision` with `restaurant_id="99929"`, `restaurant_name="CR129 Test"`, `email="cr129@test.local"`. It is idempotent.
- **Ruby:** never used for writes (P-5).

**Tests (one per V-row in §V):**
- T-1 to T-4 auth: no secret → 401; wrong secret → 401; unknown rid → 404; unknown pos_id → 404.
- T-5 to T-7 writes: valid top-level write; nested `bill_settings` write; the 4 links write.
- T-8 to T-10 preserve rules: `""`, `null` and missing key each keep the old value.
- T-11 to T-16 validation:
  - bad GSTIN → 400 `detail.field=="gstin"`
  - lowercase GSTIN is uppercased and saved
  - bad colour → 400
  - bad date_format → 400; `YYYY-MM-DD` → 200
  - `show_gstin:"false"` (string) → 400
  - `bill_logo_url:"http://…"` → 400
- T-17 to T-20 edge cases:
  - `pos_id`/`restaurant_id` in body → ignored, DB unchanged, listed in `ignored_fields`
  - unknown key → `ignored_fields`
  - empty body → 200 `updated:false`
  - bad email → 400
- T-21 smart defaults: on the first push, `currency_symbol=="₹"`, `date_format`, `show_*` true, colours and `footer_contact==phone` are filled. `invoice_prefix` is NOT saved.
- T-22 audit: `profile_updated_by=="pos"` and `profile_updated_at` are set. Check by reading back with GET export.
- T-23 to T-25 export: single export has the allowlist only (assert `api_key`, `password_hash`, `mygenie_token`, `meta_access_token` are absent); bulk export ditto plus a count; export with no secret → 401.
- T-26 invoice unit test: `generate_invoice_html(order, user_without_bill_settings)` HTML contains `₹`, not `Rs.`. Use the `_user`/`_food_order` helpers pattern from `test_cr129_invoice_regression.py`.
- T-27 campaign variables: after a PUT of `google_review_link`, the campaign variable resolver reads the new value with no re-login (AC-5). Target the `campaigns.py:370` code path through its function, or check the DB with GET export if the function can't be reached directly. IMPLEMENTATION picks one and documents it.

**Self-test:** `cd /app/backend && python -m pytest tests/test_cr129_pos_profile.py -q`. Expect all red/404 before E-1..E-3, and all green after.

---

## E-1 — NEW `backend/routers/pos_profile.py` — PUT receiver

```python
"""CR-129: POS → CRM profile / bill-settings receiver + export."""
import logging, re
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Header, Query
from pydantic import TypeAdapter, EmailStr, ValidationError

from core.database import db
from routers.auth import _PROFILE_VALIDATORS, _BILL_SETTINGS_KEYS  # CR-129: reuse (auth.py:145, :153)
from routers.pos_provision import _verify_provision_secret          # CR-129: same secret as CR-118

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pos/restaurants", tags=["POS Profile"])  # CR-129

_TOP_FIELDS = {  # CR-129: R-4
    "restaurant_name", "email", "phone", "gstin", "legal_name", "state",
    "address_line1", "address_line2", "city", "pincode", "fssai_license",
    "pan", "vat_number", "pos_name",
    "einvoice_link", "instagram_link", "google_review_link", "feedback_link",
}
_IDENTITY_FIELDS = {"pos_id", "restaurant_id"}  # CR-129: R-3 never updatable
_BS_BOOL = {"show_gstin", "show_fssai", "show_sac_code", "show_customer_gstin",
            "show_amount_in_words", "show_veg_dots", "show_loyalty_section"}
_UPPER = {"gstin", "pan"}
_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DATE_FORMATS = {"DD MMM YYYY", "DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"}  # CR-129: Q5
_EMAIL = TypeAdapter(EmailStr)
_BS_DEFAULTS = {  # CR-129: R-8 (invoice_prefix intentionally absent)
    "date_format": "DD MMM YYYY", "currency_symbol": "₹",
    "header_color": "#2B2B2B", "accent_color": "#F26B33",
    **{k: True for k in _BS_BOOL},
}
```

**Helpers** (small, single-purpose):
- `_bad(rid, field, message)`: `logger.warning("CR-129 pos_profile rejected rid=%s field=%s", rid, field)`, then raise `HTTPException(400, detail={"message": message, "field": field})`. Never log the value.
- `_is_blank(v)`: `v is None or (isinstance(v, str) and v.strip() == "")`.
- `_clean(rid, key, v, is_bs)` returns the normalised value or calls `_bad`:
  - bool keys: `isinstance(v, bool)` else bad.
  - all other keys: `isinstance(v, str)` else bad; `v = v.strip()`; uppercase if key in `_UPPER`.
  - `_PROFILE_VALIDATORS[key]` regex when present.
  - `email` goes through `_EMAIL.validate_python` (ValidationError → bad).
  - `header_color`/`accent_color` must match `_COLOR_RE`.
  - `date_format` must be in `_DATE_FORMATS`.
  - `bill_logo_url` must start with `https://`.

**Endpoint:**
```python
@router.put("/{restaurant_id}")
async def update_restaurant_profile(
    restaurant_id: str, body: dict,
    pos_id: str = Query("0001"),                                   # CR-129: P-1
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    user = await db.users.find_one({"pos_id": pos_id, "restaurant_id": restaurant_id}, {"_id": 0})
    if not user:
        raise HTTPException(404, detail="Restaurant not found")
```

**Body loop:**
- Keys in `_IDENTITY_FIELDS`, and keys not in `_TOP_FIELDS ∪ {"bill_settings"}`, go to `ignored`.
- Top-level: skip `_is_blank`; otherwise `set_dict[k] = _clean(...)`.
- `bill_settings`: if present and not a dict → bad. Otherwise, for each key: not in `_BILL_SETTINGS_KEYS` → `ignored` (as `bill_settings.k`); blank → skip; else `set_dict[f"bill_settings.{k}"] = _clean(...)`.

**No-op:** if `set_dict` is empty, return `{"updated": False, "user_id": user["id"], "updated_fields": [], "ignored_fields": ignored}`.

**Defaults (R-8):** `existing_bs = user.get("bill_settings") or {}`. For each `k, d` in `_BS_DEFAULTS`: if `_is_blank(existing_bs.get(k))` and `f"bill_settings.{k}" not in set_dict`, then `set_dict[f"bill_settings.{k}"] = d`. Then `phone = set_dict.get("phone") or user.get("phone")`; if `phone`, `footer_contact` is blank in DB and not in `set_dict`, set `bill_settings.footer_contact = phone`.

**Audit (R-9):** `set_dict["profile_updated_by"] = "pos"`; `set_dict["profile_updated_at"] = datetime.now(timezone.utc).isoformat()`.

**Write:** `await db.users.update_one({"id": user["id"]}, {"$set": set_dict})`. Dot-notation merge: no wipe, and missing `bill_settings` gets created. DB check: 44 docs have no `bill_settings`, 0 have `null`.

**Return:** `{"updated": True, "user_id", "updated_fields": sorted(set_dict keys minus audit), "ignored_fields": ignored}`. Log `logger.info("CR-129 pos_profile updated rid=%s fields=%d", ...)` (count only).

**Self-test:** `python -c "import routers.pos_profile"` from `/app/backend`, then curl PUT against the 99929 tenant (V-1, V-5, V-8). **V:** V-1…V-22.

---

## E-2 — same file: export endpoints

```python
_EXPORT_PROJECTION = {"_id": 0, "pos_id": 1, "restaurant_id": 1,
                      **{f: 1 for f in _TOP_FIELDS}, "bill_settings": 1}   # CR-129: R-10

def _export_doc(u):
    bs = u.get("bill_settings") or {}
    return {**{k: u.get(k, "") for k in ("pos_id", "restaurant_id", *sorted(_TOP_FIELDS))},
            "bill_settings": {k: bs[k] for k in sorted(_BILL_SETTINGS_KEYS) if k in bs}}

@router.get("/export")                                  # CR-129: bulk (Q6) — static path
async def export_all(pos_id: str = Query("0001"), x_pos_provision_secret: ... ):
    _verify_provision_secret(...)
    docs = await db.users.find({"pos_id": pos_id}, _EXPORT_PROJECTION).to_list(None)
    return {"count": len(docs), "restaurants": [_export_doc(u) for u in docs]}

@router.get("/{restaurant_id}/export")                  # CR-129: single
async def export_one(restaurant_id: str, pos_id: str = Query("0001"), ...):
    _verify_provision_secret(...); find_one(..., _EXPORT_PROJECTION) → 404 or _export_doc(u)
```

- Route safety: `GET /export` is static, `GET /{rid}/export` has two segments, and `POST /provision` is a different method. No overlap with `pos_provision.router`.
- Projection: the secrets are never even read from Mongo.
- **Self-test:** curl both, then `grep -c api_key` on the output → 0. **V:** V-23…V-25.

---

## E-3 — `backend/server.py`

| Line | Before | After |
|---|---|---|
| 17 | `from routers import pos_provision  # CR-118` | unchanged; insert at new line 18: `from routers import pos_profile  # CR-129` |
| 211 | `api_router.include_router(pos_provision.router)  # CR-118` | unchanged; insert after it: `api_router.include_router(pos_profile.router)  # CR-129` |

**Self-test:**
- `curl -s localhost:8001/api/health`
- `curl -s localhost:8001/openapi.json | python3 -c "import sys,json;print([p for p in json.load(sys.stdin)['paths'] if 'restaurants' in p])"` → 4 paths.
- `test_cr118_provision.py` stays 10/10.

---

## E-4 — `backend/services/invoice_generator.py` (HOTSPOT)

| Line | Before | After |
|---|---|---|
| 214 | `    cs = bs.get("currency_symbol", "Rs.")` | `    cs = bs.get("currency_symbol") or "₹"  # CR-129: Q4` |
| 455 | `    cs = bs.get("currency_symbol", "Rs.")` | `    cs = bs.get("currency_symbol") or "₹"  # CR-129: Q4` |

- Nothing else changes; prefix/date/colour fallbacks stay as they are.
- **Gate:** `pytest tests/test_cr129_invoice_regression.py -q` → 13/13. `test_inv6b` accepts Rs. or ₹, so it stays green. E-0 T-26 asserts ₹.
- **V:** V-26.

---

## E-5 — `frontend/src/pages/ProfilePage.jsx` — currency

| Line | Before | After |
|---|---|---|
| 36 | `const CURRENCY_OPTIONS = ["Rs.", "\u20B9", "INR"];` | `const CURRENCY_OPTIONS = ["\u20B9", "INR"]; // CR-129: Q4` |
| 43 | `… currency_symbol: "Rs.", footer_message: …` | `… currency_symbol: "\u20B9", footer_message: …` (+ `// CR-129` on the line) |

- Why: the current default `"Rs."` gets saved whenever a tenant clicks Save Bill. That is how the 4 `"Rs."` docs came about.
- **Self-test:** screenshot of /profile; the currency select shows ₹. **V:** V-27.

---

## E-6 — NEW `backend/migrations/cr129_fix_currency_symbol.py`

- **Pattern:** follow `migrations/cr128_set_invoice_whatsapp.py` (argparse, `load_dotenv(Path(__file__).parent.parent / ".env")`, motor).
- **Behaviour:**
  - `--dry-run` (the default) prints the `restaurant_id` of every doc with `bill_settings.currency_symbol == "Rs."`.
  - `--apply` runs `update_many({"bill_settings.currency_symbol": "Rs."}, {"$set": {"bill_settings.currency_symbol": "₹"}})` and prints matched/modified.
- Idempotent.
- **DB write: owner approval per run (A7). Run in preview first, then production after the Phase 1 deploy.**
- **Self-test:** a dry-run in preview lists 689, 523, 634, 665 (UAT). **V:** V-28.

---

## E-7 — ProfilePage.jsx view-only behind flag (Q3 HOLD) + `frontend/.env`

**`frontend/.env`:** add one key with `search_replace` (never overwrite the file): `REACT_APP_PROFILE_MANAGED_IN_POS=false`. Restart the frontend. Production gets the same key = `false` until the switch date.

**ProfilePage.jsx edits:**

| Line | Change |
|---|---|
| after 46 | `const MANAGED_IN_POS = process.env.REACT_APP_PROFILE_MANAGED_IN_POS === "true"; // CR-129: Q3 hold` |
| after 182 (`<h1>`) | `{MANAGED_IN_POS && (<div className="flex items-center gap-2 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200" data-testid="pos-managed-banner"><span className="text-sm text-amber-800 font-medium">Your profile and bill settings are managed in POS. Contact support to update.</span></div>)}` |
| 186 → after `<CardContent …>` | open `<fieldset disabled={MANAGED_IN_POS} className="m-0 p-0 border-0 min-w-0 space-y-3" data-testid="profile-fieldset">` |
| 225–227 | wrap the Save Profile `<Button>` in `{!MANAGED_IN_POS && ( … )}` |
| before 228 `</CardContent>` | close `</fieldset>` |
| 233 → after `<CardContent …>` | open `<fieldset disabled={MANAGED_IN_POS} className="m-0 p-0 border-0 min-w-0 space-y-3" data-testid="bill-settings-fieldset">` |
| 250–253 | wrap the hidden file `<input>` + Upload `<Button>` in `{!MANAGED_IN_POS && (<> … </>)}` |
| 318–320 | wrap the Save Bill `<Button>` in `{!MANAGED_IN_POS && ( … )}` |
| before 321 `</CardContent>` | close `</fieldset>` |

- **Why a fieldset:** a native `<fieldset disabled>` disables every `<input>`, `<textarea>` and `<button>` inside it. That covers the Radix Select triggers (:204, 294, 302), the Switch buttons (:282–288), the colour pickers (:266, 273), the textarea (:312) and the GSTIN/pincode/FSSAI/PAN onBlur handlers (:200, 215, 220, 221) in 2 lines, instead of about 40 per-element edits.
- Handlers, state and imports stay; they are removed in E-10.
- **Self-test:**
  - (a) flag `false`: page identical to today; Save works (regression).
  - (b) set the flag to `true` in preview, restart: banner visible, all controls disabled, no Save/Upload buttons, values still shown. Then put the flag back to `false`.
- **V:** V-29, V-30.

---

## E-8 — Phase 2: NEW `backend/migrations/cr129_validate_pos_crm_diff.py` — BLOCKED

- Read-only. For each tenant (`pos_id="0001"`), fetch the POS B1 profile and compare it field by field with the E-2 allowlist doc.
- Prints a matched / differs / missing report, plus a summary count.
- No DB writes.
- **Blocked:** the POS B1 URL, auth and response shape are unknown. Planning will add exact steps when POS delivers the contract.
- **V:** V-31 (report clean for all tenants = switch-date gate).

---

## E-9 — Phase 3a (switch date): `backend/routers/auth.py` (HOTSPOT)

| Line | Before | After |
|---|---|---|
| 395–396 | `# CR-014: Sync …` + `await _sync_mygenie_profile_fields(existing_user["id"], existing_user, profile_data)` | delete both lines |
| 458–459 | `# CR-014: Sync … (first-time user)` + `await _sync_mygenie_profile_fields(user_id, user_doc, profile_data)` | delete both lines |
| 63–101 | `async def _sync_mygenie_profile_fields(...)` body | delete. Leave a one-line `# CR-129: login profile sync removed — POS pushes via /api/pos/restaurants/{id}` |
| 46–61 | `_GSTIN_STATE_MAP` | delete (only user was :81) |

- The `refreshed_user = …find_one…` lines (:398, :460) stay.
- **Release in the same deploy:** production `REACT_APP_PROFILE_MANAGED_IN_POS=true` + frontend redeploy (view-only goes live).
- **Gate:** S0 + `test_synthetic_tenant_qa.py` 14/14+1 skip + `test_cr118_provision.py` 10/10. Ruby login works and profile fields are unchanged after login.
- **V:** V-32.

---

## E-10 — Phase 3b (after E-8 report clean): remove CRM edit paths

**auth.py:**
- Delete `@router.put("/profile")` `update_profile` (:162–211).
- Delete `@router.post("/profile/logo")` `upload_profile_logo` (:226–260).
- **KEEP:** `_PROFILE_VALIDATORS` (:145), `_BILL_SETTINGS_KEYS` (:153) (imported by pos_profile), `_LOGO_DIR` (:223–224), and `GET /profile/logo/{user_id}` (:263).
- Remove the `UploadFile, File` and `_s3` imports (:215, :221) only if nothing else uses them; grep first.

**ProfilePage.jsx:**
- Remove the flag, the fieldset wrappers and the `!MANAGED_IN_POS` guards. Make the banner permanent and render all controls disabled.
- Delete:
  - `savingProfile`, `savingBill`, `uploadingLogo`, `errors` state (:79–82)
  - `logoInputRef` (:83)
  - `set`, `setB`, `clearError` (:105–107), `validateField` (:109–121), `handleGstinBlur` (:123–131)
  - `handleSaveProfile` (:133–147), `handleSaveBillSettings` (:149–157), `handleLogoUpload` (:159–173)
  - the regex constants (:13–16), `FieldError` (:57–60)
  - the `toast`, `Upload`, `useRef` imports; `api`, `refreshUser` from `useAuth`
- Keep `GSTIN_STATE_MAP`/`INDIAN_STATES` only if the State Select still renders options.
- Remove the `REACT_APP_PROFILE_MANAGED_IN_POS` key from both `.env` files.
- **Gate:** S0 + all 4 suites. `curl -X PUT /api/auth/profile` → 404/405. /profile screenshot.
- **V:** V-33, V-34.

## E-11 — retire E-8

Delete `migrations/cr129_validate_pos_crm_diff.py` after the final report is archived in `memory/…/qa/`.

---

## §V — Verification matrix

| V | Check | AC | Edit/Test |
|---|---|---|---|
| V-1 | PUT valid top-level → 200, DB updated | AC-1 | E-1 / T-5 |
| V-2 | PUT nested bill_settings → only those keys change | AC-1 | T-6 |
| V-3 | 4 links written | Q1 | T-7 |
| V-4 | `""` preserves | AC-3 | T-8 |
| V-5 | `null` preserves | AC-3 | T-9 |
| V-6 | missing key preserves | AC-3 | T-10 |
| V-7 | invalid GSTIN → 400 `field=gstin` (+ warning log, no value) | AC-2 | T-11 |
| V-8 | lowercase GSTIN normalised | G-8 | T-12 |
| V-9 | bad colour → 400 | AC-2 | T-13 |
| V-10 | date_format: bad → 400, `YYYY-MM-DD` → 200 | Q5 | T-14 |
| V-11 | string `"false"` for bool → 400 | G-8 | T-15 |
| V-12 | non-https logo → 400 | G-11 | T-16 |
| V-13 | `pos_id`/`restaurant_id` in body ignored | Q2 | T-17 |
| V-14 | unknown key → ignored_fields | G-8 | T-18 |
| V-15 | empty body → 200 `updated:false`, no write | G-8 | T-19 |
| V-16 | bad email → 400 | Q2 | T-20 |
| V-17 | no secret / wrong secret → 401 | AC-8 | T-1, T-2 |
| V-18 | unknown rid / pos_id → 404 | AC-9 | T-3, T-4 |
| V-19 | secret env unset → 500 (code inspection; reuses CR-118 fn) | G-13 | review |
| V-20 | smart defaults on first push; prefix not saved | AC-10 | T-21 |
| V-21 | audit fields set | G-10 | T-22 |
| V-22 | PUT → invoice shows new name/footer without re-login | AC-4 | T-26 + manual invoice render on 99929 |
| V-23 | single export allowlist, no secrets | Q6 | T-23 |
| V-24 | bulk export allowlist, no secrets, count | Q6 | T-24 |
| V-25 | export without secret → 401 | AC-8 | T-25 |
| V-26 | invoice fallback ₹ when currency unset | AC-7/Q4 | E-4 / T-26 |
| V-27 | /profile currency select default ₹, no "Rs." option | Q4 | E-5 screenshot |
| V-28 | currency fix dry-run lists 4; apply → 0 left | Q4 | E-6 |
| V-29 | flag false → /profile editable, Save works (no regression) | Q3 | E-7 |
| V-30 | flag true → banner, all disabled, no Save/Upload | AC-6 | E-7 |
| V-31 | diff report clean | AC-11 | E-8 |
| V-32 | login no longer changes profile fields; login OK | Phase 3a | E-9 |
| V-33 | `PUT /auth/profile`, `POST /auth/profile/logo` gone; legacy logo GET 200 | AC-6 | E-10 |
| V-34 | campaign variable uses new link with no re-login | AC-5 | T-27 |
| V-35 | Ruby `/api/auth/me` + `/api/customers` 200 | regression | S0 |

---

## Regression Gate (A9)

| After | Run |
|---|---|
| every backend edit | S0: `/api/health` · Ruby `mygenie-login` → token (creds from env/`test_credentials.md`, never in docs) · `GET /api/customers` 200 |
| E-1…E-3 | `test_cr129_pos_profile.py` (all) + `test_cr118_provision.py` 10/10 |
| E-4 | `test_cr129_invoice_regression.py` 13/13 + T-26 |
| E-5, E-7 | screenshot + testing agent (frontend only; "report only, do not modify code") |
| Phase 1 exit | all of: `test_cr129_pos_profile.py` · `test_cr129_invoice_regression.py` 13/13 · `test_cr118_provision.py` 10/10 · `test_cr128_send_channel_resolution.py` 10/10 · `test_synthetic_tenant_qa.py` 14+1 skip |
| E-9, E-10 | Phase 1 exit set + V-32/V-33 |

**Suites missing:**
- `pos_profile.py` → E-0 (built first).
- ProfilePage → no FE framework; owner exception, use screenshot/testing agent.

## Risks

| Risk | Mitigation |
|---|---|
| Importing `routers.auth` into pos_profile creates a circular import | auth does not import pos_profile. Check with `python -c "import routers.pos_profile"` in E-1. |
| `<fieldset disabled>` doesn't block a Radix control | V-30 checks every control. Fallback: add `disabled` to that control directly. |
| Removing "Rs." from options before E-6 runs → Select shows blank for 4 tenants | Run E-6 straight after the Phase 1 deploy. Invoices already render the stored "Rs." until then (no breakage). |
| E-0 writes to UAT (synthetic rid 99929) | Same practice as CR-118 (99901/99902). Clean up later with the CR-118 test-tenant cleanup. |
| Phase 3a removes sync before POS pushes are reliable | E-9 is only allowed after V-31 is clean and the owner sets the switch date. |

## Plan output

```text
PLANNING OUTPUT
Role: PLANNING   Mode: READ-ONLY held: YES   CR: CR-129
Status: cr129_planning_plan_owner_approval_pending
Docs: planning/CR_129_IMPACT_ANALYSIS_v2.md · planning/CR_129_IMPLEMENTATION_PLAN.md
Code edits: NONE · Mongo writes: NONE
Regression plan: S0 + test_cr129_pos_profile.py (E-0 NEW) + test_cr129_invoice_regression.py + test_cr118_provision.py + test_cr128_send_channel_resolution.py + test_synthetic_tenant_qa.py
Suites missing: pos_profile.py → E-0 · ProfilePage.jsx → owner exception (screenshot/testing agent)
Owner approval needed: this plan + choices P-1…P-5 (IA v2 §5) · Phase 1 scope = E-0…E-7
Next: owner "approved" → MODE TRANSITION REQUEST → IMPLEMENTATION (Phase 1 only)
```
