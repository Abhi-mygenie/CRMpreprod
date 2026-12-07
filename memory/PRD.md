# mygenie CRM — PRD & Deployment Log

## Source
- Repo: https://github.com/Abhi-mygenie/CRMpreprod.git  
- Branch: main (public, no auth)
- Deployed: 2026-12-07

## Architecture
- **Frontend**: React (CRA + CRACO), runs on port 3000 via supervisor
- **Backend**: FastAPI (Python), runs on port 8001 via supervisor, all routes prefixed `/api`
- **Database**: MongoDB via MONGO_URL (platform-managed system key)
- **Storage**: AWS S3 (bucket: mygenie-prod, region: ap-south-1)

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
