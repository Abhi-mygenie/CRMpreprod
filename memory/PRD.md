# MyGenie CRM — Preprod Deployment

## Source
- Repo: https://github.com/Abhi-mygenie/CRMpreprod.git
- Branch: main
- Last synced: 2026-12-06

## Architecture
- **Backend**: FastAPI + Motor (async MongoDB) on port 8001
- **Frontend**: React (CRA + CRACO + Tailwind) on port 3000
- **Database**: MongoDB (preview: localhost; production: remote via MONGO_URL secret)
- **Services**: APScheduler (loyalty + campaign crons), boto3 (AWS S3), AuthKey (WhatsApp)

## What's Implemented (from repo)
- CRM login (MyGenie vendor employee auth via MYGENIE_API_URL)
- Customers management (CRUD, tags, segments, lifecycle)
- Loyalty / Points / Wallet system
- WhatsApp campaigns + templates (AuthKey integration)
- Coupons (V3), QR codes, Feedback, Invoices
- Dashboard, Analytics, POS integration, POS reporting
- CR-128: WhatsApp send-channel resolution (own vs MyGenie)
- CR-118: Zero-touch POS restaurant provisioning endpoint

## Env Variables Set
### Backend (.env + platform secrets)
- MONGO_URL: platform-managed (localhost in preview; set remote in production via Secrets tab)
- DB_NAME: mygenie
- CORS_ORIGINS: *
- MYGENIE_API_URL / LOGIN / PROFILE / CRM_TOKEN endpoints
- AUTHKEY_API_URL / TEMPLATES_URL / SYNC_URL / WEBHOOK_SECRET (secret)
- META_GRAPH_API_URL, META_APP_ID
- FRONTEND_URL, CRM_EXTERNAL_URL, PUBLIC_BACKEND_URL, REACT_APP_BACKEND_URL
- CAMPAIGN_SCHEDULER_ENABLED: false, CAMPAIGN_TIMEZONE: Asia/Kolkata
- POS_REQUEST_LOGGING_* (all disabled in preprod)
- AWS_S3_BUCKET: mygenie-prod, AWS_S3_REGION: ap-south-1
- AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY (secrets)
- CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS: 510
- JWT_SECRET (secret)

### Frontend (.env)
- REACT_APP_BACKEND_URL: preview URL (platform-managed)
- WDS_SOCKET_PORT: 443
- ENABLE_HEALTH_CHECK: false

## Status
- Backend: RUNNING, health check passing
- Frontend: RUNNING, login page loads
- All secrets set: JWT_SECRET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AUTHKEY_WEBHOOK_SECRET

## Production Deploy Note
When deploying to production:
- Set MONGO_URL to remote MongoDB connection string via Secrets tab
- DB_NAME stays: mygenie


## 2026-12-06 — CR-129 IA validated (PLANNING, read-only)
- Status `cr129_ia_validated_gaps_open`; report `crm/crm_roi_sprint/planning/CR_129_IA_VALIDATION.md` (4 BLOCKER / 8 MAJOR / 6 MINOR, 6 owner Qs). Next: owner answers → IA v2 + Implementation Plan → approval.

## 2026-12-07 — Re-sync into new pod (branch 20261207173057)

## What Was Done
1. Cloned repo from GitHub into `/tmp/CRMpreprod`
2. Synced backend/* → /app/backend/ (excluding .env)
3. Synced frontend/* → /app/frontend/ (excluding .env, node_modules)
4. Synced memory/ and tests/
5. Installed backend pip deps (excluding custom litellm to resolve conflict with emergentintegrations)
6. Installed frontend yarn deps
7. Configured backend .env with all non-secret env vars
8. Collected secrets via secrets panel: JWT_SECRET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AUTHKEY_WEBHOOK_SECRET
9. Restarted backend + frontend via supervisor — both running cleanly

## Environment Variables
### Backend (.env + secrets)
- DB_NAME=mygenie
- MYGENIE_API_URL, LOGIN/PROFILE/CRM_TOKEN endpoints set
- AUTHKEY_API_URL, TEMPLATES_URL, SYNC_URL set
- META_GRAPH_API_URL, META_APP_ID set
- FRONTEND_URL=https://crm.mygenie.online
- CRM_EXTERNAL_URL=https://crm.mygenie.online
- POS_REQUEST_LOGGING_* all set
- AWS_S3_BUCKET=mygenie-prod, AWS_S3_REGION=ap-south-1
- Secrets set: JWT_SECRET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AUTHKEY_WEBHOOK_SECRET
- **MONGO_URL** = platform-managed system key (currently points to platform MongoDB)

### Frontend (.env)
- REACT_APP_BACKEND_URL = platform preview URL (system key)
- WDS_SOCKET_PORT=443

## Pending Action (User)
- **MONGO_URL**: To point to remote MongoDB, go to:  
  `Re-publish → Secrets Tab → View & Edit → MONGO_URL → update value → Save & Re-publish`

## Backlog
- P0: Update MONGO_URL to remote MongoDB (user action required)
- P1: Verify login flow with production mygenie credentials
- P2: Test WhatsApp webhook with AUTHKEY_WEBHOOK_SECRET
- P2: Confirm S3 upload/download works with provided AWS keys

## 2026-12-07 — CR-129 Phase 1 implemented
- POS → CRM profile/bill-settings receiver `PUT /api/pos/restaurants/{rid}` + single/bulk export (secret-protected, allowlist only).
- Invoice currency default ₹; /profile ₹ default; view-only mode behind `REACT_APP_PROFILE_MANAGED_IN_POS` (false).
- Status `cr129_phase1_impl_complete_qa_pending`; next: QA → deploy with CR-118/CR-128 → Phase 2 E-8.
