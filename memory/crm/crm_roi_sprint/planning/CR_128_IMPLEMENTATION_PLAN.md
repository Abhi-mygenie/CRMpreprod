# CR-128 — Line-by-Line Implementation Plan

**Status**: `cr128_planning_impl_plan_pending_approval`
**Date**: 2026-12-05
**Role**: PLANNING (READ-ONLY) — per `control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` §A8-R2
**Risk**: CRITICAL (hotspots `core/whatsapp.py`, `routers/whatsapp.py`; live customer sends)
**Prerequisite**: IA CLOSED (`planning/CR_128_IMPACT_ANALYSIS.md` §14)
**Line refs verified against code on 2026-12-05.** Re-verify before WRITE (§A8-R3 precondition).
Code marker for every edit: `# CR-128:` / `// CR-128:`.

## Locked rules this plan implements
1. Restaurant **has own AuthKey key** → every event via own channel (unchanged behaviour). MyGenie never used.
2. Restaurant **has no own key** → only `send_bill` may go via MyGenie (`MYGENIE_AUTHKEY_API_KEY`), and only if toggle ON. All other events: skipped (unchanged).
3. Toggle `users.invoice_whatsapp_enabled`. OFF ⇒ no invoice WhatsApp on any channel. Missing value (D1) ⇒ ON if own key, OFF if not.
4. MyGenie channel uses platform-default rows (`user_id="__platform_default__"`), never the restaurant's own template rows (templates are channel-coupled).
5. Every MyGenie send logged (`logger.info` + `send_channel="mygenie"` on the log row).
6. MyGenie key never stored in Mongo, never returned by any API.

---

## E-0 — Regression suite FIRST (new file)
**File**: `backend/tests/test_cr128_send_channel_resolution.py` (new)
**Approach**: pure unit tests, `pytest` + `asyncio`. A small in-memory fake `db` (dict-backed `find_one` / `insert_one`) and `monkeypatch` on `core.whatsapp.send_single_message` → records calls, returns a success `SendResult`. **No network, no real Mongo, no real WhatsApp.** `MYGENIE_AUTHKEY_API_KEY` set via `monkeypatch.setenv` to a dummy value.
**Order**: written first; V2, V6, V7 (unchanged behaviour) must PASS on current code before E-1. The rest PASS only after E-1..E-5.
Cases = verification matrix V-1..V-12 (bottom).

---

## E-1 — Channel resolver (new function)
**File**: `core/whatsapp.py` · **Insert after line 525** (just before `async def get_event_template_config`, line 528; `get_user_authkey` is lines 522–525)

**New code**:
```python
PLATFORM_DEFAULT_USER_ID = "__platform_default__"  # CR-128
MYGENIE_CHANNEL_EVENTS = {"send_bill"}  # CR-128: only invoices may use MyGenie's number


def resolve_send_channel(user_doc: Dict[str, Any], event_type: str):  # CR-128
    """Returns (channel, api_key) or None. channel: 'own' | 'mygenie'."""
    own_key = user_doc.get("authkey_api_key")
    if event_type in MYGENIE_CHANNEL_EVENTS:
        enabled = user_doc.get("invoice_whatsapp_enabled")
        if enabled is None:  # CR-128 D1: missing ⇒ ON if own key, OFF if not
            enabled = bool(own_key)
        if not enabled:
            return None
    if own_key:
        return ("own", own_key)
    if event_type in MYGENIE_CHANNEL_EVENTS:
        mg_key = os.environ.get("MYGENIE_AUTHKEY_API_KEY")
        if mg_key:
            return ("mygenie", mg_key)
    return None
```
**What does NOT change**: `get_user_authkey` and everything else in this region.

---

## E-2 — Template config lookup supports MyGenie channel
**File**: `core/whatsapp.py` · **Line 528, 545, 559, 565**

**Current (528)**:
```python
async def get_event_template_config(db, user_id: str, event_key: str) -> Optional[Dict]:
```
**New**:
```python
async def get_event_template_config(db, user_id: str, event_key: str, channel: str = "own") -> Optional[Dict]:
    lookup_uid = PLATFORM_DEFAULT_USER_ID if channel == "mygenie" else user_id  # CR-128
```
**Lines 545, 559, 565**: `{"user_id": user_id, ...}` → `{"user_id": lookup_uid, ...}` (3 places, filter only).
**What does NOT change**: default `channel="own"` ⇒ every existing caller behaves identically. Return shape unchanged.

---

## E-3 — Log row records channel
**File**: `core/whatsapp.py`
**Line 601** (param list of `log_message_attempt`) — add after it:
```python
    send_channel: str = "own",                   # CR-128: "own" | "mygenie"
```
**Line 652** (`"channel": channel,`) — add after it:
```python
        "send_channel": send_channel,  # CR-128
```
**What does NOT change**: existing `channel` field (`"wp"`, webhook-related) untouched. All existing callers get `"own"`.

---

## E-4 — Use resolver in the shared send path
**File**: `core/whatsapp.py` · `trigger_whatsapp_event`

**E-4a · Lines 740–751 — current** (`user_doc = await db.users.find_one(` starts at 740):
```python
        user_doc = await db.users.find_one(
            {"id": user_id},
            {"_id": 0, "authkey_api_key": 1, "restaurant_name": 1,
             "einvoice_link": 1, "instagram_link": 1,
             "google_review_link": 1, "feedback_link": 1},
        )
        if not user_doc:
            return None
        api_key = user_doc.get("authkey_api_key")
        if not api_key:
            logger.debug(f"No AuthKey API key for user {user_id}, skipping WhatsApp trigger")
            return None
```
**New**:
```python
        user_doc = await db.users.find_one(
            {"id": user_id},
            {"_id": 0, "authkey_api_key": 1, "restaurant_name": 1,
             "einvoice_link": 1, "instagram_link": 1,
             "google_review_link": 1, "feedback_link": 1,
             "invoice_whatsapp_enabled": 1},  # CR-128
        )
        if not user_doc:
            return None
        resolved = resolve_send_channel(user_doc, event_type)  # CR-128
        if not resolved:
            logger.debug(f"No send channel for user {user_id} event {event_type}, skipping WhatsApp trigger")
            return None
        send_channel, api_key = resolved
        if send_channel == "mygenie":
            logger.info(f"CR-128 fallback: user={user_id} event={event_type} via MyGenie channel (reason=no_own_key)")
```
**E-4b · Line 761**: `get_event_template_config(db, user_id, event_type)` → `get_event_template_config(db, user_id, event_type, channel=send_channel)`
**E-4c · Line 851** (template media fallback filter): `{"user_id": user_id, "authkey_wid": template_id}` → `{"user_id": PLATFORM_DEFAULT_USER_ID if send_channel == "mygenie" else user_id, "authkey_wid": template_id}`
**E-4d · Line 892** (success log call): after `channel="wp",` add `send_channel=send_channel,  # CR-128`
**What does NOT change**: lines 761–870 logic (variables, brand_data, buttons, landline/phone checks), the `send_single_message` call (871), the error branch (897–933), the 18 callsites.

---

## E-5 — Manual resend uses the row's channel
**File**: `routers/whatsapp.py`

**E-5a · Lines 2364–2366 — current**:
```python
    authkey_api_key = user.get("authkey_api_key")
    if not authkey_api_key:
        raise HTTPException(status_code=400, detail="WhatsApp API key not configured")
```
**New**:
```python
    authkey_api_key = user.get("authkey_api_key")
    mygenie_key = os.environ.get("MYGENIE_AUTHKEY_API_KEY")  # CR-128
    if not authkey_api_key and not (mygenie_key and any(m.get("send_channel") == "mygenie" for m in messages)):
        raise HTTPException(status_code=400, detail="WhatsApp API key not configured")
```
**E-5b · Line 2449 — current**:
```python
            result = await send_single_message(authkey_api_key, wa_msg)
```
**New**:
```python
            _key = mygenie_key if msg.get("send_channel") == "mygenie" else authkey_api_key  # CR-128
            if not _key:
                results.append({"id": msg["id"], "success": False, "skipped": True, "error": "no_channel", "message": "No WhatsApp key for this message's channel"})
                continue
            result = await send_single_message(_key, wa_msg)
```
**What does NOT change**: grace window, media_missing logic, status update/push.
**Note**: `_lookup_template_media` (user-scoped) is unchanged — it only runs for `media_missing` rows.

---

## E-6 — Owner can see/flip the toggle
**File**: `routers/whatsapp.py`

**E-6a · GET `/api-key` line 141 projection**: add `"invoice_whatsapp_enabled": 1`.
**Line 147–150 (no user_doc)** and **152–158 (return)**: add
```python
        "invoice_whatsapp_enabled": <resolved value>,   # CR-128 (D1 applied)
        "invoice_channel": "own" | "mygenie" | "none",  # CR-128 display only
```
Resolved via `resolve_send_channel(user_doc, "send_bill")` → `invoice_channel` = its channel or `"none"`; `invoice_whatsapp_enabled` = stored value, or D1 default when missing. Import `resolve_send_channel` on line 22. **Never returns the MyGenie key.**
**E-6b · PUT `/api-key` after line 173** (`meta_app_id` block, lines 172–173):
```python
    if "invoice_whatsapp_enabled" in payload:  # CR-128
        update_fields["invoice_whatsapp_enabled"] = bool(payload.get("invoice_whatsapp_enabled"))
```
**What does NOT change**: other fields, auth (tenant-scoped `get_current_user` — owner can change only own restaurant).

---

## E-7 — Settings screen switch
**File**: `frontend/src/pages/SettingsPage.jsx`
- **Line 10** add import: `import { Switch } from "@/components/ui/switch";`
- **After line 18** state: `const [invoiceWaEnabled, setInvoiceWaEnabled] = useState(false); const [invoiceChannel, setInvoiceChannel] = useState("none");  // CR-128`
- **After line 34** (fetch): `setInvoiceWaEnabled(!!res.data.invoice_whatsapp_enabled); setInvoiceChannel(res.data.invoice_channel || "none");`
- **Line 55** PUT payload: add `invoice_whatsapp_enabled: invoiceWaEnabled`
- **After line 137** (inside card, before Save button): a row with label "Send invoices on WhatsApp", `<Switch data-testid="invoice-whatsapp-toggle">`, and text `data-testid="invoice-channel-label"`: "Sending via: your number" / "Sending via: MyGenie number" / "Not sending".
**What does NOT change**: existing inputs, POS card. Label reflects last saved state (refreshes on save via re-fetch).

---

## E-8 — Ops script: toggle per restaurant (new)
**File**: `backend/migrations/cr128_set_invoice_whatsapp.py` (pattern: `cr036_flag_legacy_media_templates.py`)
`python migrations/cr128_set_invoice_whatsapp.py --restaurant-id <id> --on|--off` → `users.update_one({"restaurant_id": id}, {"$set": {"invoice_whatsapp_enabled": bool}})`; prints matched/modified. **DB write → owner approval per run (§A7).**

## E-9 — Ops script: platform-default template (new)
**File**: `backend/migrations/cr128_set_platform_default_template.py`
`--wid <id> --name <template name> --mapping "1=customer_name,2=restaurant_name,3=einvoice_link"` → upserts
- `whatsapp_event_template_map` `{user_id:"__platform_default__", event_key:"send_bill", template_id:str(wid), template_name, is_enabled:true}`
- `whatsapp_template_variable_map` `{user_id:"__platform_default__", template_id:str(wid), mappings:{"{{1}}":..}, modes:{}}`
Re-run = change template. Same placeholders ⇒ pass the same mapping. **DB write → owner approval per run.**
Mapping key format: verified in code (`core/whatsapp.py:484` strips braces) — see Planning checklist.

---

## Files WILL change
`core/whatsapp.py` (E-1..E-4) · `routers/whatsapp.py` (E-5, E-6) · `frontend/src/pages/SettingsPage.jsx` (E-7) · new: `tests/test_cr128_send_channel_resolution.py`, `migrations/cr128_set_invoice_whatsapp.py`, `migrations/cr128_set_platform_default_template.py`.

## Files WILL NOT change
`models/schemas.py` · `routers/pos.py` and all 18 trigger callsites · `core/whatsapp_variables.py` · webhook handler · campaigns · coupons/loyalty/wallet · `.env` files (key already in secrets).

## Verification matrix (E-0, AuthKey mocked)
| # | Setup | Expected |
|---|---|---|
| V-1 | send_bill, toggle OFF, own key | no send, no log |
| V-2 | send_bill, toggle missing, own key (D1) | sent via own key, own mapping, `send_channel=own` |
| V-3 | send_bill, toggle ON, own key | sent via own key |
| V-4 | send_bill, toggle missing, no own key (D1) | no send |
| V-5 | send_bill, toggle ON, no own key, env key, platform row | sent via MyGenie key, platform mapping, `send_channel=mygenie`, info log |
| V-6 | points_earned, no own key, toggle ON, env key | no send (MyGenie never used) |
| V-7 | points_earned, own key | sent via own key (unchanged) |
| V-8 | send_bill, toggle ON, no own key, no env key | no send |
| V-9 | send_bill, toggle ON, no own key, env key, no platform row | no send |
| V-10 | resend of `send_channel=mygenie` row, tenant has no key | uses env key, no 400 |
| V-11 | GET /api-key response | contains toggle + channel; no MyGenie key anywhere |
| V-12 | MyGenie send body | restaurant_name from restaurant's own record |

**Regression**: S0 smoke (health, login, settings page renders) + S1 WhatsApp flow scoped to `send_bill` (variables + button values resolve, send ok on mocked AuthKey, status webhook updates row via `(message_id, customer_phone)`) + **S1 POS order flow — `send_bill` fires if mapped** (behaviour of `POST /api/pos/orders` changes for keyless restaurants even though `routers/pos.py` is not edited) + full existing `backend/tests` collect/run (no new failures).
**Live-safe E2E (§A7 CRITICAL)**: one `send_bill` on the owner-named test restaurant to owner-named test numbers only, via (a) own channel and (b) MyGenie channel; confirm delivery tick + `send_channel` on the log row. Never part of the automated gate (§A9 rule 4).
**Live send** (separate owner approval): only owner-named test restaurant + test numbers, after E-9 run with the approved wid.

## Effort
E-0 2.5h · E-1..E-4 2h · E-5 0.5h · E-6 0.5h · E-7 1h · E-8/E-9 1h · regression + QA handover 1.5h ≈ **9h**.

## Planning checklist (§A8-R2 / v0.1 Role 2)
| Step | Done | Evidence |
|---|---|---|
| Item registered | ✅ | register row 78 (back-filled 2026-12-05 — was missing after intake) · dashboard · intake doc |
| Code reality | ✅ NONE | no `CR-128` markers; no `__platform_default__` rows; 0 users with toggle (preview DB read) |
| Conflicts | ✅ none | last commit on the 3 files = repo sync `e63525c`; no other open CR in dashboard editing `core/whatsapp.py` / `routers/whatsapp.py` / `SettingsPage.jsx` |
| Data flow traced | ✅ | IA §2–3 (send path, 18 callsites, resend path) |
| Risk | ✅ CRITICAL | live customer sends, shared send chokepoint |
| Mapping key format | ✅ verified in code | `build_body_values` (`core/whatsapp.py:484`) strips braces → `{{1}}` and `1` both work; E-9 writes `{{n}}` like the UI |
| Tenant isolation (B9) | ⚠ noted | E-2 lookup with `user_id="__platform_default__"` is intentionally not tenant-scoped; read-only, holds no tenant data, used only on MyGenie channel |
| Owner decisions | ✅ all ruled | Q1–Q6, B1, B2, P-Q3, P-Q4, D1 (DECISIONS_LOG 2026-12-05) |

## Regression plan by path (§B7 exit gate)
| Touched file | Required suites (§B7) | Present? | Coverage |
|---|---|---|---|
| `core/whatsapp.py` | `tests/test_cr069_button_mapping.py`, `tests/test_bugs_020_023_cr069_073.py` + S1 WhatsApp | ❌ both absent | E-0 `tests/test_cr128_send_channel_resolution.py` (owner B2-a) |
| `routers/whatsapp.py` | `tests/test_cr039_webhook.py`, `test_cr036_b2_media_missing.py`, `test_cr036_b3_media_chunked_resend.py`, `test_cr061_gate_removal.py`, `test_cr066_template_validation.py`, `test_cr069_button_mapping.py`, `test_bug009_cr042_cr043.py` | ❌ all absent | E-0 (V-10, V-11) + S1 WhatsApp resend/settings |
| `frontend/src/pages/SettingsPage.jsx` | none mapped | — | S0 (page renders, no console errors) |
| Whole suite | existing `backend/tests/*` | ✅ 22 files | run; pre-existing failures recorded as-is |

```text
Planning complete: CR-128
Stage: Both (IA closed + line-by-line Implementation Plan)
Code reality: NONE
Risk: CRITICAL
Files WILL change: core/whatsapp.py · routers/whatsapp.py · frontend/src/pages/SettingsPage.jsx · NEW tests/test_cr128_send_channel_resolution.py · NEW migrations/cr128_set_invoice_whatsapp.py · NEW migrations/cr128_set_platform_default_template.py
Files WILL NOT touch: models/schemas.py · routers/pos.py + 18 trigger callsites · core/whatsapp_variables.py · webhook handler · campaigns · coupons/loyalty/wallet · .env
Owner decisions: none open
Docs: planning/CR_128_IMPACT_ANALYSIS.md · planning/CR_128_IMPLEMENTATION_PLAN.md · DECISIONS_LOG.md · CR_STATUS_DASHBOARD.md · 00_register row 78
Regression plan: E-0 (V-1..V-12) + S0 + S1 WhatsApp (send_bill) + existing backend/tests
Suites missing: tests/test_cr069_button_mapping.py, tests/test_bugs_020_023_cr069_073.py, tests/test_cr039_webhook.py, tests/test_cr036_b2_media_missing.py, tests/test_cr036_b3_media_chunked_resend.py, tests/test_cr061_gate_removal.py, tests/test_cr066_template_validation.py, tests/test_bug009_cr042_cr043.py → covered by E-0 per owner ruling B2-a (not a rebuild of those suites)
Mode: READ-ONLY held: YES    Code edits made: NONE    Data written: NONE
Next: Gate approval → Implementation (E-0 first)
```

```text
MODE TRANSITION REQUEST
From: PLANNING (READ-ONLY)   To: IMPLEMENTATION (WRITE)
Trigger: line-by-line plan complete; owner asked to follow agent prompt gates
Registered ID: CR-128        Risk: CRITICAL
Plan/approval on file: planning/CR_128_IMPLEMENTATION_PLAN.md (approval: NONE yet)
Regression suites available for files in scope: NO (§B7 suites absent) → E-0 per owner B2-a
Hotspot touch approval needed (§A7): core/whatsapp.py, routers/whatsapp.py
I will not edit code until the owner replies "approved" (or equivalent).
```

## Self-audit vs `control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` (2026-12-05, second pass)
| Rule | Status | Note |
|---|---|---|
| A3 Mode Lock (no edits to `/app/backend/**`, `/app/frontend/**`) | ⚠ **1 deviation** | Copied 2 handover files (docs, no app logic) into `frontend/public/cr128-handoff/` for download because the owner asked for downloadable files ("give me dowlaoble fiel for both also … approved go ahead"). No transition block printed. Remove the folder after download. |
| A7 CRITICAL minimum: "full gate + owner approval + **audit note**" | ✅ added | This table is the audit note. |
| A7 CRITICAL regression: "full suites of hotspot + **live-safe E2E**" | ✅ added | Hotspot suites absent → E-0 (B2-a); live-safe E2E added above. |
| A7 approvals: **schema / API contract change** | ⚠ flagged | New fields `users.invoice_whatsapp_enabled`, `whatsapp_message_logs.send_channel`; `GET/PUT /api/whatsapp/api-key` gains `invoice_whatsapp_enabled`, `invoice_channel` (additive). Part C: schema changes = CRITICAL → owner must approve this explicitly with the plan. |
| A7 approvals: hotspot touch, DB script writes, live sends | ✅ | MODE TRANSITION REQUEST lists hotspots; E-8/E-9 runs + live send each need separate owner OK. |
| A9 rule 4 (no live sends in automated gate) | ✅ | E-0 mocks AuthKey. |
| B6 S1 content | ✅ fixed | Added POS order flow (`send_bill`) and webhook check to S1 scope. |
| Event-key coverage | ✅ verified | `send_bill_manual` / `send_bill_auto` normalise to `send_bill` before trigger (`routers/pos.py:2513–2516`), so `MYGENIE_CHANNEL_EVENTS={"send_bill"}` covers all invoice paths. |
| R2 Forbidden "writing test code" | ✅ | E-0 described as cases only; no test code in plan. |
| R2 Forbidden "answering owner questions on owner's behalf" | ✅ | All rulings quoted from owner. |
| A10 Doc-Sync: same status code register / dashboard / intake / IA / plan | ✅ fixed | Intake doc header was missing it → added. |
| A11 Session-End: dashboard snapshot **replaced** | ✅ fixed | Old 2026-07-29 snapshot replaced (it held a plaintext credential → D-17). |
| A2 Security | ✅ | No keys/numbers in docs; MyGenie key only in secrets. |
| A5 assumed contract | ⚠ open | MyGenie-channel delivery webhook routing not verified (no MyGenie WABA yet) — owner prerequisite, not coded against. |
