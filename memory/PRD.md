# MyGenie CRM — PRD & Project Memory

## Source
- Repo: https://github.com/Abhi-mygenie/CRMpreprod.git  (branch: main)
- Deployed as-is, no code edits

## Architecture
- **Backend**: FastAPI (Python) on port 8001 — `server.py` + modular routers in `backend/routers/`, core logic in `backend/core/`, models in `backend/models/`, services in `backend/services/`
- **Frontend**: React (CRA via CRACO) on port 3000 — `frontend/src/`
- **Database**: MongoDB via platform-managed `MONGO_URL`, `DB_NAME=mygenie`

## What's Been Implemented (deployed 2026-12-08)
- Full repo sync from GitHub (backend, frontend, memory dirs)
- Backend env configured with all known non-sensitive values
- Secrets set via secure panel: `JWT_SECRET`, `AUTHKEY_WEBHOOK_SECRET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
- All backend dependencies installed (`requirements.txt`)
- All frontend dependencies installed (`yarn install`)
- Backend health check passing: `{"status":"healthy"}`
- Frontend login page loading correctly (MyGenie logo + Sign In form)
- Memory directory synced from repo (full history of handover docs)

## Environment Variables (Backend)
| Key | Value / Status |
|-----|---------------|
| MONGO_URL | Platform-managed (local MongoDB in preview) |
| DB_NAME | mygenie |
| JWT_SECRET | Set via secrets panel |
| AUTHKEY_WEBHOOK_SECRET | Set via secrets panel |
| AWS_ACCESS_KEY_ID | Set via secrets panel |
| AWS_SECRET_ACCESS_KEY | Set via secrets panel |
| AWS_S3_BUCKET | mygenie-prod |
| AWS_S3_REGION | ap-south-1 |
| MYGENIE_API_URL | https://preprod.mygenie.online |
| META_GRAPH_API_URL | https://graph.facebook.com/v21.0 |
| META_APP_ID | 874516431301713 |
| CAMPAIGN_SCHEDULER_ENABLED | false |
| CORS_ORIGINS | * |
| CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS | 510 |

## Note on MONGO_URL
`MONGO_URL` is platform-managed (system key) — cannot be changed via the secrets panel.  
In preview it uses the local MongoDB instance with `mygenie` database.  
To point to a remote DB in production, configure MONGO_URL at deploy time (Re-publish → Secrets Tab).

## Key CRM Features (from codebase)
- Authentication via MyGenie vendor employee API (preprod.mygenie.online)
- Customer management & segmentation
- WhatsApp campaign management
- Template builder (WhatsApp)
- Loyalty program, coupons, wallet
- POS integration & reporting
- Analytics & feedback
- S3 media uploads (AWS)
- APScheduler for campaign & loyalty cron jobs

## Backlog / Next Steps
- P0: Configure remote MongoDB for production via deployment secrets
- P0: Validate login flow against preprod.mygenie.online
- P1: Deploy to production (publish)
- P1: Confirm FRONTEND_URL / CORS_ORIGINS align with final domain
- P2: Enable campaign scheduler (`CAMPAIGN_SCHEDULER_ENABLED=true`) when ready
