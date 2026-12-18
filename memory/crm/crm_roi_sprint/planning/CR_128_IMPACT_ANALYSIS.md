# CR-128 — Impact Analysis (PLANNING, READ-ONLY)

**Status**: `cr128_planning_impl_plan_pending_approval`
**Date**: 2026-12-05
**Role**: PLANNING (READ-ONLY) — booted per `control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` §A8-R2
**Intake**: `../discovery/CR_128_ZERO_CONFIG_MYGENIE_CHANNEL_INVOICE_WHATSAPP_INTAKE.md` (gate CLOSED, Q1–Q6 locked)
**Risk**: CRITICAL (customer-impacting live sends under a shared sender identity; hotspots `core/whatsapp.py`, `routers/whatsapp.py`, `models/schemas.py`)
**No application code changed. No data written. All findings below are read-only code/DB tracing.**

---

## 1. Goal restated (from locked rulings)
An **on/off** invoice-WhatsApp toggle per restaurant, changeable by the MyGenie team (ops script) **and** the restaurant owner (Settings screen). When **on**: send via the restaurant's **own** AuthKey channel if configured, else via the **shared MyGenie** channel (env creds). Branding comes from the restaurant record. Restaurants with their own channel send **everything** via their own channel (MyGenie number never used). Restaurants without one: **only invoices** go via MyGenie, using the platform-default `send_bill` mapping. Fallback to the MyGenie number is logged.

## 2. How sending actually works today (verified)
- Sending is **100% AuthKey-driven**. `core/whatsapp.py:44 send_single_message(api_key, message)` posts to `AUTHKEY_API_URL` with `Authorization: Basic <api_key>`. **The `api_key` alone determines the sender number/WABA.** The template `wid` must exist under that AuthKey account.
- `meta_waba_id` / `meta_access_token` are used **only for template CRUD/sync** (`routers/whatsapp.py` Meta paths), **not for sending**. `brand_number` is sender display/config.
- **Implication A (critical for design):** to send via MyGenie, the essential env var is **`MYGENIE_AUTHKEY_API_KEY`**, and the invoice template's `wid` must be the one **approved under MyGenie's own AuthKey/WABA**. A template `wid` approved under a restaurant's own AuthKey is NOT usable on the MyGenie channel and vice-versa.
- **Implication B:** therefore the **platform-default mapping is channel-coupled** — it is only valid when sending via the MyGenie channel. A restaurant on its *own* channel must use its *own* template+mapping. "Inherit the default" applies to MyGenie-channel restaurants only.
- **Branding already works regardless of channel**: `trigger_whatsapp_event` reads `brand_data` (restaurant_name, einvoice_link, instagram_link, google_review_link, feedback_link) from the restaurant's `users` doc (`core/whatsapp.py:752–758`) and feeds `build_body_values`. Q6 needs no new branding plumbing — only a template whose variables carry those fields.

## 3. The send path and its callsites
`send_bill` fires at **`routers/pos.py:1636`** (every POS order with an identified customer) and the manual path at `routers/pos.py:2614` (which normalizes `send_bill_manual`/`send_bill_auto` → `send_bill` at `pos.py:2515–2516`).
`trigger_whatsapp_event` (`core/whatsapp.py:~710`) is the single chokepoint for ALL events and has **18 callsites** across pos, pos_loyalty, points, coupons, wallet, loyalty, loyalty_jobs, feedback_service. **CR-128 changes the shared function, so every event flows through the edit** — scope discipline (invoice-only) must be enforced inside the function, not by editing callsites.

The two places that read the tenant key and have no fallback:
- `core/whatsapp.py:748–751` — event path: `api_key = user_doc.get("authkey_api_key")`; if empty → silent `return None`.
- `routers/whatsapp.py:2364–2366` — manual resend: raises HTTP 400 if empty.

Mapping resolution: `core/whatsapp.py:528 get_event_template_config(db, user_id, event_key)` queries `whatsapp_event_template_map` **and** `whatsapp_template_variable_map`, both **strictly `user_id`-scoped**. A platform default requires a fallback lookup in **both** collections (mapping + variable map).

## 4. Files WILL change (proposed scope — invoice-only)
| File | Change | Risk |
|---|---|---|
| `core/whatsapp.py` | In `trigger_whatsapp_event`: (1) resolve channel = own-if-`authkey_api_key`-else-MyGenie-env, **gated by the per-restaurant toggle + event==`send_bill`**; (2) when falling back to MyGenie, **log** (restaurant id, event, reason); (3) `get_event_template_config` + variable-map lookup: fall back to a `platform_default` scope when the restaurant has no own row (MyGenie channel only). | CRITICAL (hotspot, 18 callsites share it) |
| `routers/whatsapp.py` | Resend path (`:2364`): same channel-resolution + toggle gate; keep 400 only when neither own nor MyGenie available. | HIGH (hotspot) |
| `routers/whatsapp.py` `GET/PUT /api-key` | Owner reads/saves the toggle; shows which channel invoices use; never returns the MyGenie key. | HIGH |
| `frontend/src/pages/SettingsPage.jsx` (WhatsApp section) | Invoice WhatsApp switch + "Sending via" line. | MEDIUM |
| `backend/scripts/` (2 new ops scripts) | Set toggle per restaurant; set/change platform-default template id + variable mapping. | LOW (ops) |
| `backend/.env` (DEPLOYMENT, not IMPLEMENTATION) | Add `MYGENIE_AUTHKEY_API_KEY` (+ optional `MYGENIE_BRAND_NUMBER`, `MYGENIE_META_WABA_ID`, `MYGENIE_META_ACCESS_TOKEN`). Secrets via the secure secrets flow, never printed. | config |
| DB seed (DEPLOYMENT/migration, owner-approved) | One `whatsapp_event_template_map` + `whatsapp_template_variable_map` row at `user_id="__platform_default__"`, `event_key="send_bill"`, `template_id=<MyGenie invoice wid>`. | data write — owner gate |

## 5. Files WILL NOT change
`models/schemas.py` (no WhatsApp settings model exists — `/api-key` PUT takes a raw dict; verified), `core/coupon.py`, `core/loyalty*.py`, `routers/customers.py`, `routers/campaigns.py`, `core/campaign_jobs.py`, `services/invoice_generator.py`, `routers/scan.py`, the 18 trigger callsites (unchanged — gating is inside the shared function), all frontend except the Settings WhatsApp section.

## 6. Blockers (both RESOLVED 2026-12-05 — see §11)
### B1 — No platform-admin surface exists (Q4 has no home)
`grep` across `routers/auth.py`, `core/auth.py`, `models/schemas.py` and the whole backend: **no `super_admin` / `is_admin` / `platform_admin` / admin router**. Auth is purely tenant-scoped by `user_id`. An "admin-controlled per-restaurant toggle" has nowhere to live today. Options for the owner:
- (B1-a) Set the toggle **via an ops script / direct DB field** (no UI) — smallest scope, matches "configuration at our side", no new auth concept. **Rec.**
- (B1-b) Build a real platform-admin role + screen — large scope creep, new auth surface, CRITICAL.
- (B1-c) Operate MyGenie sends from a designated internal tenant only — narrowest, but doesn't give per-restaurant control.
→ **Owner decision needed. Recommend B1-a for v1.**

### B2 — No WhatsApp regression net present (Regression Gate BLOCKED)
Part B §B7 maps `core/whatsapp.py` / `routers/whatsapp.py` to suites `test_cr039_webhook.py`, `test_cr066_template_validation.py`, `test_cr069_button_mapping.py`, `test_bug009_cr042_cr043.py`, `test_cr036_*`, `test_cr061_gate_removal.py`. **None of these exist** in `backend/tests/` (present suites are coupon/phone/intl/feedback only). Per §A9.2 + §A8-R2 exit gate, editing these hotspots with no suite = **BLOCKED — no regression net**. Options:
- (B2-a) Planning adds **E-0: build a CR-128 send-channel-resolution suite** (toggle on/off, own-vs-MyGenie selection, platform-default inheritance, fallback-logging, invoice-only scoping) before any send-path edit. **Rec.**
- (B2-b) Owner signs a written exception.
→ **Owner decision needed. Recommend B2-a.**

## 7. Blast radius
**CRITICAL.** The edit is inside the single shared `trigger_whatsapp_event`, through which 18 event callsites flow. A scoping mistake (not restricting the new MyGenie fallback to `send_bill` + toggle-on) would make **every event for every keyless tenant start sending live from the MyGenie number**. Invoice sends are customer-facing and per-message irreversible. Requires S1 WhatsApp flow checks + the new E-0 suite + the live-send owner gate (§A9.4, owner-named recipient/tenant).

## 8. Regression plan (Planning exit-gate requirement)
- **Smoke set:** S0 (services/health/login/list/page render) + **S1 WhatsApp flow** (Part B §B6: variables resolve, body+button built, AuthKey send ok, status webhook updates) — restricted to `send_bill`.
- **Suites to run:** none exist for these hotspots → **see B2**. Proposed E-0 new suite: `backend/tests/test_cr128_send_channel_resolution.py`.
- **Live send:** NOT in any automated gate; owner must name the recipient/tenant for a live MyGenie-channel test (§A9.4).

## 9. Open owner questions (Planning)
| # | Question | Rec |
|---|---|---|
| **P-Q1 (B1)** | Where does the admin toggle live? | B1-a (DB field set via ops script; no new admin UI) |
| **P-Q2 (B2)** | Regression net for the send-path edit? | B2-a (build `test_cr128_*` as E-0 before edits) |
| **P-Q3** | Confirm the MyGenie **invoice template `wid`** (approved under MyGenie's AuthKey/WABA) that the platform-default mapping points to. | needed before seeding the default row |
| **P-Q4** | Is `MYGENIE_AUTHKEY_API_KEY` alone sufficient for your AuthKey account, or is a separate sender/`brand_number` required? | confirm against the live MyGenie AuthKey account |

## 10. Effort (code only; excludes WABA/BSP business setup)
Env fallback + channel resolution + fallback logging (`core/whatsapp.py`, `routers/whatsapp.py`) ~2h · platform-default mapping + variable-map inheritance ~2.5h · toggle field + ops-set path ~1h · **E-0 new regression suite ~2.5h** · S1 + live-send verification ~1.5h. **Total ~9.5h** (was ~7.5h at intake; +2h for the missing regression net).

---

```
PLANNING — Impact Analysis complete: CR-128
Files WILL change: core/whatsapp.py (CRITICAL) · routers/whatsapp.py (HIGH) · SettingsPage.jsx (MEDIUM) · 2 ops scripts (LOW) · .env (config) · platform-default DB seed (owner-gated)
Regression plan: S0 + S1 WhatsApp (send_bill scope)
Suites missing: YES — all §B7 WhatsApp suites absent → Regression Gate BLOCKED (see B2); E-0 new suite proposed
Blockers: NONE (B1, B2 resolved §11; D1 ruled §12)
Mode: READ-ONLY held: YES    Code edits made: NONE    Data written: NONE
IA GATE: CLOSED 2026-12-05. Next: line-by-line Implementation Plan (PLANNING) → owner approval → WRITE. Live send additionally needs template id, webhook setting, test restaurant/numbers (§13).
```

## 11. Owner rulings (2026-12-05)
- B1: shared on/off field; MyGenie team (ops) AND restaurant owner (own Settings screen) can change it.
- B2: Option A — E-0 regression suite first. Must assert toggle OFF ⇒ nothing sent. Automated tests mock AuthKey; live verification only on a designated test restaurant + allow-listed test numbers.
- P-Q4: API key alone sufficient; env/secret `MYGENIE_AUTHKEY_API_KEY`.
- P-Q3: RULED — template id kept in Mongo platform-default record. If MyGenie's template id changes, update that one DB record (no republish). Actual `wid` still to be supplied.
- Secret: owner to enter `MYGENIE_AUTHKEY_API_KEY` via secure secrets card.
- Channel rule confirmed: own channel ⇒ all messages via own channel; no own channel ⇒ invoices only via MyGenie.
- Template change: data only (template id + variable mapping record via ops script). No code change, no republish. Same placeholders ⇒ mapping reused; different placeholders ⇒ mapping re-entered. Restaurant values (name, e-invoice link) auto-filled per restaurant.
- Secret `MYGENIE_AUTHKEY_API_KEY` saved (secrets card, 2026-12-05). Not in Mongo, never returned by API.

## 12. New findings from planning (2026-12-05)
- **D1 — existing restaurants (RULED 2026-12-05, owner: "agree"):** restaurants sending invoices on their own number today have no toggle value; a strict "missing = off" would STOP their invoices. Rec: missing value = ON if own key, OFF if no own key.
- **Resend:** log rows must record which channel sent them (`send_channel`) so a resend uses the same number.
- **Delivery ticks:** MyGenie's AuthKey account must point its delivery-report webhook at our existing webhook URL, else sent/delivered/read won't update for MyGenie sends (owner/ops prerequisite).

## 13. Remaining before WRITE
| Item | Who | Blocks |
|---|---|---|
| ~~D1 default for existing restaurants~~ | Owner | RULED: missing toggle = ON if own key, OFF if not |
| Approve line-by-line Implementation Plan | Owner | coding |
| MyGenie invoice template id (approved) | Owner | live send only |
| MyGenie AuthKey webhook setting | Owner/ops | live delivery ticks only |
| Test restaurant + test numbers | Owner | live send only |

## 14. IA GATE CLOSED (2026-12-05)
All owner rulings locked (Q1–Q6, B1, B2, P-Q3, P-Q4, D1, channel rule). Correction found while closing: `models/schemas.py` has no WhatsApp settings model → moved to WILL NOT change. Existing log field `channel` (="wp") is unrelated → new field named `send_channel`. Next: line-by-line Implementation Plan.
