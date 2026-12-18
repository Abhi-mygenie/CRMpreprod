# HANDOVER — CR-128 Planning → (1) Intake agent → (2) Implementation agent

**Date**: 2026-12-05
**From**: PLANNING agent (READ-ONLY the whole session)
**Governance**: follow `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` — print PRE-FLIGHT first.
**Status code**: `cr128_planning_impl_plan_pending_approval`
**Code edits made: NONE · Mongo writes: NONE · Live sends: NONE**

---

## 1. What CR-128 is (plain words)
Let a restaurant send **invoice** WhatsApp messages even if it has not set up its own WhatsApp (AuthKey) account — by sending from **MyGenie's own WhatsApp number**.

- Restaurant **has its own WhatsApp channel** → **everything** goes from its own number (same as today). MyGenie's number is never used.
- Restaurant **has no own channel** → **only invoices** (`send_bill`) go from MyGenie's number. All other messages: not sent (same as today).
- Per-restaurant switch **"Send invoices on WhatsApp"** (`users.invoice_whatsapp_enabled`). OFF = no invoice WhatsApp at all.
- Restaurant's name / e-invoice link appear **inside** the message; the WhatsApp chat header shows "MyGenie" (Meta limitation).

## 2. Owner decisions (all locked — quote verbatim, do not re-ask)
| # | Decision | Owner words |
|---|---|---|
| Q2 | MyGenie credentials in env/secrets, not Mongo | "we can have in env these values" |
| Q3 / P-Q3 | Template id + variable mapping in **Mongo** platform-default rows; template change = data update, no code | "ok for now keep in db" |
| Q4 | ON: own channel if configured else MyGenie · OFF: nothing | "mode off nothing mode on if custom channel configured use that else mygenie" |
| Logging | Every MyGenie fallback logged | "yes log shd be there" |
| Q5 | Invoice (`send_bill`) only for now | (intake) |
| B1 | Switch controlled by MyGenie team (ops script) **and** restaurant owner (Settings screen) | "we will keep at our side" + "yes" (owners can flip) — **supersedes** intake text "restaurant owner does not" |
| B2 | Build regression suite **first** (E-0). Toggle OFF ⇒ nothing sent. No messages to real customers — tests mock AuthKey; live only on a test restaurant + test numbers | "Option A … no message should in customer data so we need to test on specific numbers and specific restaurant" |
| P-Q4 | `MYGENIE_AUTHKEY_API_KEY` alone is enough; lives in env | "key shd be fine and this will be in env right" |
| Channel rule | MyGenie only if no own channel, else everything via own | "MyGenie's number only if they dont use there own channel else everythg from there channel" |
| D1 | Missing toggle value ⇒ ON if restaurant has own key, OFF if not | "1 agree" |
| Process | No gate jumping; implementation by a different agent; intake agent first | "we cant jump gate…" / "first intake agent will be called, not implementation" |

## 3. Package contents (`CR_128_HANDOFF_PACKAGE.zip`)
| File | Use |
|---|---|
| `CR_128_ZERO_CONFIG_MYGENIE_CHANNEL_INVOICE_WHATSAPP_INTAKE.md` | → `crm/crm_roi_sprint/discovery/` (note: its Q4 "owner does not control toggle" is superseded by B1 above) |
| `CR_128_IMPACT_ANALYSIS.md` | → `crm/crm_roi_sprint/planning/` (IA CLOSED, §11–§14 hold rulings) |
| `CR_128_IMPLEMENTATION_PLAN.md` | → `crm/crm_roi_sprint/planning/` (line-by-line E-0…E-9, V-1…V-12) |
| `extracts/DECISIONS_LOG_CR128_entries.md` | append to your `memory/DECISIONS_LOG.md` |
| `extracts/CR_STATUS_DASHBOARD_CR128_section.md` | add to your `memory/CR_STATUS_DASHBOARD.md` |
| `extracts/REGISTER_CR128_row.md` | add to `00_register/ROI_MEASUREMENT_CR_REGISTER.md` (renumber row) |
| `extracts/PROJECT_BASELINE_D16_D17.md` | D-16 (register missing CR-124…127) + D-17 (plaintext password masked in dashboard) — verify on your branch first |
| `extracts/PRD_CR128_lines.md` | append to `memory/PRD.md` |
| `HANDOVER_2026-12-05_CR128_PLANNING.md` | this file |

Extracts (not whole files) because your branch has its own newer copies of the shared docs — **merge, never overwrite**.

---

## 4. STEP 1 — INTAKE agent (READ-ONLY) — do this first
1. PRE-FLIGHT on your branch (branch, sha, tests present, services, `test_credentials.md`).
2. Copy the 3 CR-128 docs into the paths above.
3. Merge the extracts into your branch's register / dashboard / decisions log / PRD. Use your branch's next free register row. One status code everywhere (register = dashboard = IA header = plan header).
4. Check CR-128 is not already registered / conflicting on your branch (duplicate check). Check no other open CR is editing `core/whatsapp.py`, `routers/whatsapp.py`, `frontend/src/pages/SettingsPage.jsx`.
5. **Re-verify every line reference in the plan against your branch's code** (they were checked on branch `20261205-065715` @ `3359d95`). Record any drift in the plan; do not change the design.
6. Check whether CR-124…127 are registered on your branch → keep or drop D-16 accordingly.
7. Check secret `MYGENIE_AUTHKEY_API_KEY` exists in your environment (`secrets_list`). **It was saved only in the planning environment — if missing, the owner must enter it again via the secret card. Never in chat, never in docs.**
8. Exit: register + dashboard + docs aligned; print intake output block with `Mode: READ-ONLY held: YES`, `Code edits made: NONE`.

## 5. STEP 2 — IMPLEMENTATION agent (WRITE) — only after owner says "approved"
**Preconditions**: intake sync done · plan line refs re-verified · owner "approved" quoted · MODE TRANSITION REQUEST printed (READ-ONLY → WRITE, hotspots `core/whatsapp.py`, `routers/whatsapp.py`).

Order (details in the plan):
| Step | What |
|---|---|
| E-0 | `backend/tests/test_cr128_send_channel_resolution.py` — fake db + mocked `send_single_message`, **no network, no real sends**. Unchanged-behaviour cases must pass on current code before E-1. |
| E-1 | `resolve_send_channel()` in `core/whatsapp.py` (the decision rule) |
| E-2 | `get_event_template_config(..., channel)` → MyGenie channel reads `user_id="__platform_default__"` rows |
| E-3 | log row gets `send_channel` (`own`/`mygenie`) — existing `channel="wp"` field is unrelated, keep it |
| E-4 | `trigger_whatsapp_event` uses the rule; `logger.info` on MyGenie fallback |
| E-5 | resend uses the row's channel |
| E-6 | `GET/PUT /api/whatsapp/api-key` → `invoice_whatsapp_enabled` + `invoice_channel`; **never return MyGenie key** |
| E-7 | Settings screen switch + "Sending via" line (data-testids in plan) |
| E-8 | `backend/migrations/cr128_set_invoice_whatsapp.py` (ops) |
| E-9 | `backend/migrations/cr128_set_platform_default_template.py` (ops) |

Code markers `# CR-128:` / `// CR-128:` on every edit. WILL NOT touch: `models/schemas.py`, `routers/pos.py` + 18 trigger callsites, `core/whatsapp_variables.py`, webhook handler, campaigns, coupons/loyalty/wallet, `.env` files.

**Separate owner approvals required**: each run of E-8 / E-9 against real data · any live send (owner-named test restaurant + test numbers only).

**Regression gate**: E-0 V-1…V-12 + S0 + S1 WhatsApp (`send_bill`) + existing `backend/tests`. §B7 suites for both hotspots are absent → E-0 is the owner-approved cover (B2-a).

## 6. Still needed from the owner (not blocking coding; blocking live send)
1. MyGenie's approved invoice template id (for E-9) + its variable list.
2. MyGenie AuthKey account delivery-report webhook pointed at our existing AuthKey webhook URL (else sent/delivered/read ticks won't update for MyGenie sends).
3. Test restaurant id + 1–2 test phone numbers.
4. Confirmation that MyGenie's WhatsApp Business number is live with AuthKey.

## 7. Warnings
- `trigger_whatsapp_event` is shared by **18 event callsites**. The MyGenie fallback must be restricted to `send_bill` **inside** the function — a mistake sends every event for every keyless restaurant from MyGenie's number. V-6 guards this.
- Templates are channel-coupled: never use a restaurant's own template id on MyGenie's channel or vice versa.
- Preview DB (planning env) had 1 user, 0 mappings — no real data to verify against; mapping key format was verified from code (`build_body_values` strips braces).
- Earlier session note: the initial summary-style implementation plan was replaced by the line-by-line plan — use only the plan in this package.

## 7b. Self-audit vs agent prompt v0.2 (owner asked twice)
- Fixed: register row, status code on all CR docs, v0.1 output block + ★ lines, §B7 suites by path, conflicts, CRITICAL audit note, live-safe E2E, S1 POS `send_bill`, dashboard snapshot replaced.
- **Owner must explicitly approve the schema/API change** with the plan: new fields `users.invoice_whatsapp_enabled`, `whatsapp_message_logs.send_channel`; `/api/whatsapp/api-key` gains `invoice_whatsapp_enabled`, `invoice_channel` (additive).
- Deviation: handover copies placed in `frontend/public/cr128-handoff/` for download (owner request) — do **not** carry that folder to your branch; delete it.
- Roles this session: INTAKE → PLANNING (auto-approved READ-ONLY→READ-ONLY). Regression Result: N/A (no WRITE role).

## 8. Next agent — resume here
1. Intake agent: §4 steps 1–8.
2. Owner reviews plan → says "approved".
3. Implementation agent: §5, starting E-0.
