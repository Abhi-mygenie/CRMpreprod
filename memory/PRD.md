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

## Re-sync (2026-12-05)
- Rsync'd latest main branch into /app (preserving .git, .emergent, backend/.env, frontend/.env, node_modules)
- Updated backend/.env with all 29 env vars from problem statement (DB_NAME=mygenie, POS logging, scheduler, AWS, Authkey, Meta, MyGenie endpoints)
- Collected 4 secrets via secure card: JWT_SECRET, AUTHKEY_WEBHOOK_SECRET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
- Re-installed backend Python packages from requirements.txt (excluding custom litellm URL — emergentintegrations handles it)
- Backend healthy: `{"message":"DinePoints API - Loyalty & CRM for Restaurants"}`
- Frontend healthy: MyGenie CRM login page renders at preview URL
- Memory dir verified: 28/28 files match remote main branch exactly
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
