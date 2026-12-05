# CR-128 — Zero-Config Invoice WhatsApp via a Shared MyGenie Channel

**Status**: `cr128_planning_impl_plan_pending_approval`
**Date Registered**: 2026-12-05
**Reporter**: Owner ("what is the possibility i can use Mygenie channel to send invoice whats app without using any change in setting… how branding, mapping everything can be automated or defaulted so no configuration is required")
**Classification**: CR (architecture / platform-default sending path — code + config, business decision gated)
**Severity**: P2 (enhancement; onboarding friction removal, not a breaking defect)
**Risk**: **CRITICAL** (customer-impacting live WhatsApp sends under a shared MyGenie sender identity; touches hotspot files `core/whatsapp.py`, `routers/whatsapp.py` (`models/schemas.py` later found NOT needed — IA §14); depends on a MyGenie-owned WABA + BSP registration — business decision)
**Duplicate check**: NOT a duplicate. CR-004 built the tenant-credential send path; CR-014 built the e-invoice link; CR-069 added button mapping; CR-019 fixed `send_bill` event-key routing. **No existing CR provides a platform-level credential fallback or a platform-default event→template mapping.** CR-016 (dynamic event registry, deferred) is adjacent but tenant-scoped, not a zero-config platform default.
**No application code changed. No data written. All findings below are read-only.**

> **Superseded at planning (2026-12-05)**: Q4 "restaurant owner does not control the toggle" → owner B1: MyGenie team **and** restaurant owner (Settings) can change it. D1: missing toggle ⇒ ON if own key, OFF if not. See IA §11–§14.

---

## 1. Problem Statement
Today, before a restaurant can send an invoice WhatsApp, the owner/tenant must: (1) enter AuthKey/Meta credentials in Settings, (2) create & approve a template, (3) sync it into CRM, (4) map it to the `send_bill` event and enable it, (5) optionally set branding links. Every new restaurant repeats all five steps. The owner wants a **zero-config** path: invoices send automatically through a **MyGenie-owned WhatsApp channel** with branding/mapping **defaulted**, so a new tenant needs no WhatsApp setup at all, while still allowing a tenant to override with its own channel later.

## 2. Code reality — where each value lives today
| Value | Location today | Code ref |
|---|---|---|
| `authkey_api_key`, `brand_number`, `meta_waba_id`, `meta_access_token`, `meta_app_id` | **Mongo `users` doc (per tenant)** | `routers/whatsapp.py:141–170` (settings GET/PUT) |
| Event→template mapping + `is_enabled` | **Mongo `whatsapp_event_template_map` (per tenant)** | `routers/whatsapp.py:1358–1416` |
| Templates (synced from AuthKey/Meta) | **Mongo `custom_templates` / `templates` (per tenant)** | `routers/whatsapp.py` sync paths |
| Branding links (`restaurant_name`, `einvoice_link`, `instagram_link`, `google_review_link`, `feedback_link`) | **Mongo `users` doc**, read at send time | `core/whatsapp.py:752–758` |
| Shared infra endpoints `AUTHKEY_API_URL`, `AUTHKEY_TEMPLATES_URL`, `AUTHKEY_SYNC_URL`, `META_GRAPH_API_URL` | **env (already platform-wide)** | `core/whatsapp.py:16`, `routers/whatsapp.py:192/605/989/1107` |

**The blocker in code**: the event send path reads the tenant key and silently returns when it is absent — **no platform fallback exists**:
```
core/whatsapp.py:748   api_key = user_doc.get("authkey_api_key")
core/whatsapp.py:749   if not api_key:
core/whatsapp.py:750       logger.debug(f"No AuthKey API key for user {user_id}, skipping WhatsApp trigger")
core/whatsapp.py:751       return None
```
The manual resend path does the same with a hard error (`routers/whatsapp.py:2364–2366`, HTTP 400 "WhatsApp API key not configured").

## 3. Owner's proposed design (verbatim intent, mapped to architecture)
| # | Owner point | Architecture mapping |
|---|---|---|
| 1 | Credentials can live in env | One **shared MyGenie channel** credential set in env (`MYGENIE_AUTHKEY_API_KEY`, `MYGENIE_BRAND_NUMBER`, `MYGENIE_META_WABA_ID`, `MYGENIE_META_ACCESS_TOKEN`). Send path falls back to env when the tenant's Mongo `authkey_api_key` is empty. |
| 2 | Template auto-populated once built; if the same template is reused across restaurants, is mapping automatic or put in env? | Template is approved **once** under the shared MyGenie WABA → exists platform-wide. For mapping, **recommend a single platform-default mapping document in Mongo (not env)**, inherited when the tenant has no own mapping. This removes steps 3 & 4 for the common case. |
| 3 + 4 | Approve + map not required every time | Satisfied by (2): approve once centrally; the default mapping is inherited by every tenant automatically. |
| 5 | Event is "invoice" — put in env? other possibility? | The event key (`send_bill`) is already a fixed code constant — it does **not** belong in env. Instead: auto-enable `send_bill` by pointing it at the default template via the platform-default mapping, and **derive branding links at send time** from the restaurant record. |
| 6 | "These values are in Mongo, right?" | **Yes** — tenant credentials + mappings + branding are in Mongo (`users`, `whatsapp_event_template_map`); only shared infra URLs are in env (see §2). |

## 4. Recommended architecture (for Planning to confirm)
1. **Shared credentials → env** (one MyGenie channel): send path falls back to env when tenant key empty. The single real code change is a small fallback in `core/whatsapp.py` (and the resend path in `routers/whatsapp.py`).
2. **Default template + default event→template mapping → one platform-default document in Mongo** (e.g. `whatsapp_event_template_map` with `scope: "platform_default"`, or a dedicated `platform_defaults` collection), inherited when the tenant has no own row. **Env is rejected for mapping** — mapping is data that grows and should be editable without redeploys and overridable per tenant.
3. **Branding links → auto-derived at send time** from the restaurant/tenant profile (`core/whatsapp.py:752–758` already reads them from `users`), so no per-tenant WhatsApp branding step.
4. **Per-tenant override preserved**: a tenant that sets its own `authkey_api_key`/mapping keeps using its own channel (existing behavior unchanged).

**Net effect**: steps 3 (approve) and 4 (map) happen **once centrally**; a new restaurant sends invoices with **no configuration**.

## 5. Blast radius
**CRITICAL.** Flipping a missing-key silent-skip into a platform-wide live send means **every tenant without its own key would start sending real customer WhatsApp messages through a shared MyGenie number**. This is customer-impacting and effectively irreversible per message. Requires: opt-in/opt-out control, per-tenant allowlist (mirror of existing `CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS`), rate/volume safeguards, and the live-send owner gate (Part A §A2 / §A9.4).

## 6. Hard dependency — business decision (NOT a code item)
The zero-config route only exists if MyGenie **owns a WhatsApp Business Account / WABA and sender number** and holds the **Meta/BSP (AuthKey) relationship** permitting sends on behalf of tenant restaurants under the shared sender identity, plus a **template-brand policy** (how the restaurant name/brand appears when the sender is MyGenie, not the restaurant). Without this, the env credential has nothing valid to send through. **This is the real blocker; the code is small.**

## 7. Dependencies & conflicts
| Item | Relation |
|---|---|
| CR-004 (WhatsApp integration) | Provides the tenant-credential send path this CR adds a fallback to |
| CR-014 (e-invoice link) | Supplies `einvoice_link` used in the invoice message — already auto-derived |
| CR-019 (`send_bill` event-key fix) | `send_bill` is the target event; mapping must use the corrected key |
| CR-069 (button mapping) | Default template must carry correct button-variable mapping if it has buttons |
| CR-016 (dynamic event registry, deferred) | Adjacent; this CR's platform-default is a narrower, platform-scoped version |
| `CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS` env | Pattern to reuse for a platform-send allowlist |

## 8. Owner Questions (to lock before Planning)
| # | Question | Options | Recommendation |
|---|---|---|---|
| **Q1** | Does MyGenie own (or will it register) a shared WhatsApp WABA + sender number + BSP relationship to send on tenants' behalf? | (a) yes, proceed · (b) not yet — park until registered | **(b)** park code until the account exists; this is the real blocker |
| **Q2** | Credential storage for the shared channel | (a) env (`MYGENIE_*`) · (b) a single admin-managed DB record | **(a) env** (consistent with infra URLs; no secret in DB/API) |
| **Q3** | Mapping default location | (a) platform-default doc in Mongo + tenant override · (b) env constant | **(a)** — data that grows, editable, overridable |
| **Q4** | Default-send opt-in model | (a) opt-in allowlist per restaurant (reuse `*_ALLOWED_*` pattern) · (b) on for all tenants without own key | **(a)** — controlled rollout; avoids surprise live sends |
| **Q5** | Scope of zero-config events | (a) `send_bill` (invoice) only · (b) invoice + other events | **(a)** invoice only first |
| **Q6** | Brand identity on the shared number | (a) template shows restaurant name via body/header variable · (b) generic MyGenie branding | **(a)** keep the restaurant's identity in the message |

## 9. Effort estimate (code only — excludes the business/BSP setup)
| Scope | Hours |
|---|---|
| Env fallback in `core/whatsapp.py` + resend path `routers/whatsapp.py` | ~1.5h |
| Platform-default mapping lookup (inherit when tenant has none) + seed | ~2.5h |
| Allowlist/opt-in guard + volume safeguard | ~1.5h |
| Tests (fallback, default inheritance, override precedence, allowlist) | ~2h |
| **Total (code)** | **~7.5h** |

---

```
Intake complete: CR-128
Classification: CR (platform-default / shared-channel invoice sending — code + config, business-gated)
Severity: P2
Risk: CRITICAL (customer-impacting shared-identity live sends; hotspot files; business-decision dependency)
Duplicate check: NOT a duplicate (CR-004/014/019/069 are tenant-scoped; no platform fallback/default exists)
Evidence: captured (send path silent-skip at core/whatsapp.py:748–751; values' location mapped Mongo vs env)
Blast radius: CRITICAL
Docs updated: discovery/CR_128_ZERO_CONFIG_MYGENIE_CHANNEL_INVOICE_WHATSAPP_INTAKE.md · CR_STATUS_DASHBOARD.md · DECISIONS_LOG.md · PRD.md
Next: Owner answers Q1–Q6 (Q1 is the gate) → Planning (Impact Analysis + Implementation Plan). No WRITE role until owner approves AND the shared WABA exists.
```

## 10. Owner Rulings — LOCKED 2026-12-05
| # | Question | Ruling |
|---|---|---|
| **Q1** | Shared MyGenie WABA + number + BSP exists/registering? | **Yes (a).** Business gate OPEN — code may eventually be written once the account is live. |
| **Q2** | Shared credential storage | **env (a)** — `MYGENIE_AUTHKEY_API_KEY`, `MYGENIE_BRAND_NUMBER`, `MYGENIE_META_WABA_ID`, `MYGENIE_META_ACCESS_TOKEN`. No secret in DB or API responses. |
| **Q3** | Default mapping location | **Platform-default Mongo doc + tenant override (a).** Owner: "keep this part documented for future when we do next event." Documented in §11 below for the next event; today invoice is a single default row. |
| **Q4** | Control model | **Per-restaurant admin-controlled on/off toggle** (see §12). When ON: own channel if configured, else MyGenie. When OFF: nothing. Fallback to the MyGenie number MUST be logged. |
| **Q5** | Event scope | **`send_bill` (invoice) only for now (a).** Future events follow the §11 pattern (no code/schema change). |
| **Q6** | Brand identity | **Restaurant brand in message content (a).** Noted limitation: the WhatsApp sender display name stays "MyGenie" (property of the shared number); only message content carries the restaurant brand. |

## 11. Mapping architecture (documented for future events — Q3/Q5)
Mapping lives in `whatsapp_event_template_map` with a **scope** field:
- `scope = "platform_default"` → the MyGenie default rows that every restaurant inherits.
- `scope = <restaurant user_id>` → that restaurant's override rows.

**Send-time resolution order:** restaurant override row → platform-default row → skip.

**Adding a future event** (beyond invoice) = (1) approve one shared template under the MyGenie WABA, (2) insert one `platform_default` row mapping the new event_key → that template. **No code change, no schema change, no redeploy.** Aligns with deferred CR-016 (dynamic event registry).

Today: a single `platform_default` row `send_bill → shared invoice template`. It does not "grow" yet; it grows only as future events, per-restaurant overrides, or template swaps are added — which is exactly why this is DB (editable live, per-restaurant) and not env (static, redeploy-only, global).

## 12. Control model (Q4) — per-restaurant invoice WhatsApp toggle (REVISED 2026-12-05)
A single **admin-controlled, per-restaurant on/off toggle**:
| Toggle | Behavior | Credential source |
|---|---|---|
| `off` | No invoice WhatsApp sent | — |
| `on` | Send invoice; **own channel if the restaurant has its own creds configured, else the shared MyGenie channel** | own: tenant `users.authkey_api_key` / Meta creds · else: env `MYGENIE_*` (Q2) |

- **Who sets it:** MyGenie **admin** only (not the restaurant owner). The admin owns the on/off switch; the system owns the own-else-MyGenie resolution automatically.
- **Auto-graduation:** a restaurant that later configures its own channel silently switches from MyGenie → own, no admin action needed.
- **Fallback logging (owner-ruled MUST):** whenever the toggle is `on` and the send falls back to the MyGenie number because the restaurant's own creds are absent/broken, CRM MUST log it (restaurant id, event, reason) so an unexpected send from the MyGenie sender is traceable.
- Supersedes the earlier 3-state mode and the opt-in-allowlist idea in §4/§8-Q4.
- Stored per restaurant (e.g. a field on `users`, admin-settable). Planning to confirm the exact field/admin surface.

## INTAKE GATE: CLOSED (2026-12-05). Mode: READ-ONLY held: YES. Code edits made: NONE.
**Prereqs for next role (Planning)**: owner ruling on Q1 (business gate) + Q2–Q6; confirmation MyGenie WABA/number/BSP exists; regression suites for `routers/whatsapp.py` (Part B §B7 list) present.
