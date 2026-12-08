# HANDOVER — CR-128 Implementation + QA Session

**Date**: 2026-12-05
**From**: Implementation + QA agent
**Governance**: `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md`
**Status code**: `cr128_qa_pass_2026_12_05_deploy_pending`
**Branch**: `main` @ `efdbcdd`
**Code edits made**: YES (E-0..E-9) · **Mongo writes**: YES (E-9 platform-default seed + toggle tests) · **Live sends**: YES (2 — test + order 858)

---

## 1. What was delivered

CR-128: Zero-Config Invoice WhatsApp via MyGenie's Shared Channel.
Restaurants without their own AuthKey can now send invoice WhatsApp messages through MyGenie's shared number, controlled by a per-restaurant on/off toggle.

## 2. Implementation steps completed (E-0 through E-9)

| Step | File | What |
|---|---|---|
| E-0 | `tests/test_cr128_send_channel_resolution.py` (NEW) | Regression suite — 10 tests, V-1..V-9 + V-12 |
| E-1 | `core/whatsapp.py` | `resolve_send_channel()` — decision rule (own/mygenie/none) |
| E-2 | `core/whatsapp.py` | `get_event_template_config()` gains `channel` param → `__platform_default__` lookup |
| E-3 | `core/whatsapp.py` | `log_message_attempt()` gains `send_channel` field on log rows |
| E-4 | `core/whatsapp.py` | Wired resolver into `trigger_whatsapp_event` (4 sub-edits) |
| E-5 | `routers/whatsapp.py` | Resend path uses `send_channel` from the log row |
| E-6 | `routers/whatsapp.py` | GET/PUT `/api/whatsapp/api-key` returns/accepts `invoice_whatsapp_enabled` + `invoice_channel` |
| E-7 | `frontend/src/pages/SettingsPage.jsx` | Toggle switch "Send invoices on WhatsApp" + "Sending via" label |
| E-8 | `migrations/cr128_set_invoice_whatsapp.py` (NEW) | Ops script: toggle per restaurant |
| E-9 | `migrations/cr128_set_platform_default_template.py` (NEW) | Ops script: seed platform-default template |

**Code markers**: `# CR-128:` / `// CR-128:` on 44 lines across 6 files.

**Files NOT touched** (per plan): `models/schemas.py`, `routers/pos.py`, all 18 trigger callsites, `core/whatsapp_variables.py`, webhook handler, campaigns, coupons/loyalty/wallet.

## 3. New env variable

| Variable | Purpose | Status |
|---|---|---|
| `MYGENIE_AUTHKEY_API_KEY` | MyGenie's shared AuthKey API key for the fallback channel | ✅ Set in preview secrets. **Must be set in production env before deploy.** |

## 4. QA results — 21 PASS, 1 SKIP, 0 FAIL

| Category | Checks | Result |
|---|---|---|
| S0 Smoke (health, login, page render) | 3 | 3 PASS |
| S1-1 Pytest suite (V-1..V-12) | 10 | 10 PASS |
| S1-2 Variable resolution | 1 | PASS |
| API (GET/PUT toggle, no key leak) | 4 | 4 PASS |
| Frontend (toggle + label) | 2 | 2 PASS |
| Live E2E (orders 857, 858) | 3 | 3 PASS |
| V-10 Resend mygenie row | 1 | SKIP (no failed rows to resend) |

## 5. Live E2E results

| Order | Channel | Variables | Status |
|---|---|---|---|
| 857 | mygenie | ❌ Wrong (3-var mapping, einvoice_link in {{3}}) | read — message delivered but content wrong |
| **858** | **mygenie** | **✅ Correct (6-var: Rs.50, 000858, Cash, 05 Dec 2026)** | **read — delivered + read by customer** |

Order 857's wrong mapping was caused by the initial E-9 seed using 3 variables instead of 6. Re-seeded with correct mapping. Order 858 confirmed correct.

## 6. Owner decisions recorded this session

- Plan APPROVED (E-0..E-9 + schema/API change + WRITE transition)
- Test credentials: owner@ruby.com / *** (Ruby, restaurant_id 672)
- Template WID: 57067 (temporary — owner will change later, mapping stable)
- Test phones: 7505242216, 7602832339
- Test restaurant: Ruby (672)
- Correct mapping: `1=customer_name, 2=restaurant_name, 3=amount, 4=restaurant_order_id, 5=payment_method, 6=order_date`

## 7. ⚠ Items requiring validation / action before production

| # | Item | Severity | Action needed |
|---|---|---|---|
| **H-1** | **`MYGENIE_AUTHKEY_API_KEY` must be set in production env** | BLOCKER | Add to production backend env before or at deploy time |
| **H-2** | **Run E-9 on production DB** after deploy | BLOCKER | `python migrations/cr128_set_platform_default_template.py --wid 57067 --name "generics_bill" --mapping "1=customer_name,2=restaurant_name,3=amount,4=restaurant_order_id,5=payment_method,6=order_date"` |
| **H-3** | **Ruby's own AuthKey is empty** | NOTE | `authkey_api_key=""` in DB — not caused by CR-128 but means Ruby currently uses MyGenie channel. Restore if Ruby should use own channel. |
| **H-4** | **WID 57067 is temporary** | NOTE | Owner said "we will change WID but variables, mapping etc will not change". When new WID is ready, re-run E-9 with `--wid <new_wid>`. |
| **H-5** | **Webhook routing for MyGenie sends** | NOTE | Owner is checking if MyGenie AuthKey delivery-report webhook is pointed at CRM's existing webhook URL. Without this, sent/delivered/read status won't update for MyGenie-channel messages. |
| **H-6** | **V-10 (resend of mygenie failed row) not tested live** | MINOR | Code path is correct (E-5 inspected), but no real failed mygenie row exists to trigger a live resend test. Will be verified naturally when a MyGenie send fails in production. |
| **H-7** | **einvoice_link goes in button URL, not body** | NOTE | The "View Bill" button at the bottom of the template carries the invoice link. This is handled by the existing button mapping system (CR-069), not by CR-128 body variables. Confirm the button variable mapping is correct on the MyGenie template. |

## 8. Deployment checklist

1. ☐ Set `MYGENIE_AUTHKEY_API_KEY` in production env
2. ☐ Deploy code (all 6 files)
3. ☐ Run E-9 on production DB (seed platform-default template)
4. ☐ Verify: take a test order on Ruby → WhatsApp received with correct variables
5. ☐ Verify: restaurant WITH own key still sends via own channel (unchanged)
6. ☐ Confirm MyGenie AuthKey webhook routing

## 9. Memory docs updated this session

- `memory/DECISIONS_LOG.md` — 12 CR-128 entries (intake through QA)
- `memory/CR_STATUS_DASHBOARD.md` — CR-128 section + latest snapshot + D-17 passwords masked
- `memory/crm/crm_roi_sprint/00_register/ROI_MEASUREMENT_CR_REGISTER.md` — rows 78-82 (CR-124..128)
- `memory/PRD.md` — CR-128 lines
- `memory/PROJECT_BASELINE_2026-09-08.md` — D-16 + D-17 resolved
- `memory/test_credentials.md` — Ruby creds + test phones
- `memory/crm/crm_roi_sprint/discovery/CR_128_*.md` — intake doc (v2)
- `memory/crm/crm_roi_sprint/planning/CR_128_*.md` — IA + plan (v2)
- `memory/HANDOVER_2026-12-05_CR128_PLANNING.md` — planning handover (from previous agent)

## 10. Next agent — resume here

1. Owner confirms order 858 WhatsApp received correctly (pending their response)
2. If passed → advance status to `cr128_qa_pass_deploy_pending`
3. Deploy: set env var + push code + run E-9 on prod DB
4. Post-deploy: verify with a real order on Ruby
5. When WID changes: re-run E-9 with new `--wid`
