# MyGenie CRM — Deployment PRD

## Original Problem Statement
Deploy the existing React frontend repo directly into `/app` and run it as-is, with no code edits.
- Source: https://github.com/Abhi-mygenie/CRMpreprod.git (branch: main)
- Public repo, no auth required

## Architecture
- **Backend**: FastAPI (Python) on port 8001, served at `/api`
- **Frontend**: React (CRA + CRACO) on port 3000
- **Database**: MongoDB — `mygenie` DB (local in preview; remote via MONGO_URL at deploy)
- **Scheduler**: APScheduler — campaigns & loyalty cron jobs

## What Was Implemented (2026-12-18)

### Deployment
- Cloned repo from GitHub (branch: main) into `/app`
- Backend: `server.py` + `routers/`, `models/`, `core/`, `services/`, `templates/`, `migrations/` all deployed
- Frontend: `src/`, `public/`, `tailwind.config.js`, `postcss.config.js`, `jsconfig.json` deployed
- Platform craco.config.js preserved (Emergent overlay + visual-edits)
- Backend `requirements.txt` updated from repo; all Python deps installed
- Frontend `package.json` updated from repo; `yarn install` completed

### Environment Variables Set
**Backend .env (non-secret values):**
- DB_NAME=mygenie
- MYGENIE_API_URL, login/profile/crm-token endpoints
- AUTHKEY URLs (api, templates, sync)
- META_GRAPH_API_URL, META_APP_ID
- FRONTEND_URL, CRM_EXTERNAL_URL, PUBLIC_BACKEND_URL
- Campaign scheduler settings (disabled)
- POS request logging settings (disabled)
- AWS_S3_BUCKET=mygenie-prod, AWS_S3_REGION=ap-south-1
- CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS=510

**Secrets stored (via Secrets Panel):**
- JWT_SECRET ✅
- AUTHKEY_WEBHOOK_SECRET ✅
- AWS_ACCESS_KEY_ID ✅
- AWS_SECRET_ACCESS_KEY ✅

### MONGO_URL Note
- Preview: uses local MongoDB (mongodb://localhost:27017)
- Production: Set remote MongoDB URL via → Re-publish → Secrets Tab → View & edit → `MONGO_URL`

## Core Features (from repo)
- Restaurant CRM — customer management, loyalty, campaigns
- WhatsApp messaging via AuthKey
- POS integration, invoices, analytics
- QR scan / feedback / wallet / segments / templates

## Backlog / P0 Items
- P0: Set remote MONGO_URL for production via Secrets Tab
- P1: Verify login flow with actual MyGenie credentials against preprod API
- P1: Test campaign scheduler in production with CAMPAIGN_SCHEDULER_ENABLED=true
