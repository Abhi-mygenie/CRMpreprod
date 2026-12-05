# MyGenie CRM - Deployment Record

## Problem Statement
Deploy the existing CRMpreprod React frontend + FastAPI backend repo directly into `/app` and run it as-is, with no code edits.

## Source
- Repository: https://github.com/Abhi-mygenie/CRMpreprod.git
- Branch: main

## Architecture
- **Frontend**: React (CRA + Craco) with Tailwind CSS, Shadcn UI, Radix UI
- **Backend**: FastAPI with Motor (async MongoDB), APScheduler
- **Database**: Remote MongoDB (52.66.232.149) — `mygenie` database
- **External Integrations**: MyGenie API (preprod), Authkey.io (WhatsApp), Meta Graph API, AWS S3

## What's Been Implemented (2026-11-02)
- Cloned CRMpreprod main branch into /app (frontend + backend + data + memory)
- Preserved platform files (.emergent, .git, .env configs)
- Installed all backend Python dependencies (filtered litellm/emergentintegrations conflict)
- Installed all frontend Node dependencies via yarn
- Backend running on port 8001, frontend on port 3000
- Health check passing: `{"status":"healthy"}`

## Pending / Action Items
- **P0**: Update backend `.env` with real secrets (MONGO_URL password, JWT_SECRET, AWS keys)
- **P1**: Verify full login flow once real MongoDB credentials are set
- **P2**: Validate all CRM features (customers, campaigns, WhatsApp, POS, invoices)

## Backend Env Keys Requiring Real Values
- `MONGO_URL` — MongoDB password (currently REPLACE_ME)
- `JWT_SECRET` — JWT signing key (currently REPLACE_ME)
- `AWS_ACCESS_KEY_ID` — AWS S3 access key (currently REPLACE_ME)
- `AWS_SECRET_ACCESS_KEY` — AWS S3 secret key (currently REPLACE_ME)

## 2026-11-02 — CR-126 Indian Landline Phone Support: CODE COMPLETE (awaiting QA)
- `core/phone.py` accepts Indian landlines (10 digits starting 1-5); new `classify_phone_type`.
- `phone_type` is stored on 9 customer write paths (pos/customers/scan). WhatsApp events and campaigns skip customers tagged landline.
- Code only, no backfill (old records are tagged in DQ-1 Wave C, CR-085-B). Tests: pytest 21/21, live 9/9 on a fake outlet, cleaned up.
- Next: QA of CR-126, then DQ-1 Wave A (CR-113/114/115/110 amend/BUG-028).
- 2026-11-02: CR-126 QA PASS 46/46 (report qa/CR_126_QA_REPORT.md). Next: owner smoke → deploy → DQ-1 Wave A.
- 2026-11-02: Session handover written: crm/crm_roi_sprint/handoff/SESSION_2026_11_02_HANDOVER_CR126_AND_PRE_WAVE_A_RECHECK.md (includes the mandatory R1–R10 recheck before Wave A).
- 2026-11-02: R3 live checks PASS (9/9 + 16/16, fake outlets only, real collection counts unchanged). CR-127 (Unknown customer name recovery) REGISTERED, intake `crm/crm_roi_sprint/discovery/CR_127_UNKNOWN_CUSTOMER_NAME_RECOVERY_INTAKE.md`; owner Qs Q1–Q5 open.
- 2026-11-02: CR-127 owner rulings locked (Q1–Q5). Intake gate closed. The forward fix joins Wave A G2. Next: Planning.
- 2026-11-02: CR-127 shared number = a customer whose orders carry more than N distinct names (N proposed at Planning, suggestion 2).
- 2026-11-02: R10 Wave A drift recheck done (planning/WAVE_A_R10_PLAN_DRIFT_RECHECK_2026_11_02.md). G1 mostly delivered by CR-124; G2 BUG-038 already fixed, realtime pid likely done, +CR-127a, +CR-114 metrics; G3 line drift only; G4 BLOCKED (push_and_refresh_tokens.py missing). Owner Qs R10-Q1..Q3 open.
- 2026-11-02: R8 closed — owner chose to KEEP the 7 CAFE 103 QA test customers (no deletion). Remaining pre-Wave-A blockers: R6 (CR-126 deploy) and R7 (CR-069 smoke).

# PRD.md — CR-128 lines

- 2026-12-05: CR-128 REGISTERED (INTAKE) — Zero-Config Invoice WhatsApp via a shared MyGenie channel: platform env credential fallback (`MYGENIE_*`) when tenant has no `authkey_api_key` + platform-default `send_bill`→template mapping inherited when tenant has none + branding auto-derived at send time + per-tenant override preserved. P2 / CRITICAL risk. Real blocker = business decision (MyGenie-owned WABA + number + BSP), not the ~7.5h code. WRITE blocked until owner rules Q1–Q6 and the shared WABA exists. Intake: `crm/crm_roi_sprint/discovery/CR_128_ZERO_CONFIG_MYGENIE_CHANNEL_INVOICE_WHATSAPP_INTAKE.md`.
- 2026-12-05: CR-128 owner rulings Q1–Q6 LOCKED. Q1=yes (gate open), Q2=env creds, Q3=platform-default Mongo mapping + tenant override (documented for future events), Q4=per-restaurant admin on/off toggle (ON = own channel if configured else MyGenie; OFF = nothing; MyGenie-fallback MUST be logged), Q5=send_bill only for now, Q6=brand in message content (sender name stays MyGenie). Intake gate CLOSED, design frozen. WRITE still blocked until shared WABA is live. Next: Planning on owner go-ahead.
- 2026-12-05: CR-128 IMPACT ANALYSIS done (PLANNING, read-only) — `crm/crm_roi_sprint/planning/CR_128_IMPACT_ANALYSIS.md`. Sending is AuthKey-only (→ `MYGENIE_AUTHKEY_API_KEY` + MyGenie-approved template `wid`); platform-default mapping is channel-coupled; branding already auto-derives (Q6 free); edit lands in shared `trigger_whatsapp_event` (18 callsites) → scope to send_bill+toggle. TWO BLOCKERS: B1 no platform-admin surface (toggle has no home → rec DB field via ops script); B2 no WhatsApp regression suites exist (Gate BLOCKED → rec build `test_cr128_*` as E-0). Open P-Q1..P-Q4. Effort ~9.5h. WRITE still blocked until WABA live.
- 2026-12-05: CR-128 PLANNING COMPLETE — IA closed; line-by-line plan `crm/crm_roi_sprint/planning/CR_128_IMPLEMENTATION_PLAN.md` (E-0 suite first … E-9 ops scripts). Owner rulings: own channel ⇒ all via own; no own channel ⇒ invoices only via MyGenie; toggle by ops + owner Settings; D1 missing toggle ⇒ ON if own key else OFF; template id in Mongo. Owner approved handoff: next = INTAKE agent on implementation branch (registry sync), then IMPLEMENTATION agent. No code written. Status `cr128_planning_impl_plan_pending_approval`.
- 2026-12-05: CR-128 PLAN APPROVED by owner. Test restaurant: Ruby (672), WID 57067 (temp), test phones: 7505242216/7602832339. Schema/API change approved. `MYGENIE_AUTHKEY_API_KEY` saved. Next: Implementation E-0→E-9. Status `cr128_approved_implementation_pending`.
