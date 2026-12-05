# MyGenie CRM — Preprod Deploy

## Source
- Repo: https://github.com/Abhi-mygenie/CRMpreprod.git (branch: main)
- Deployed as-is, no code edits

## Architecture
- Backend: FastAPI (Python) — /app/backend/server.py
- Frontend: React (CRA + craco) — /app/frontend/
- DB: MongoDB (platform-managed in preview; production DB at 52.66.232.149/mygenie)

## What's Implemented (synced from repo)
- Full CRM frontend (login, customers, points, wallet, coupons, campaigns, analytics, etc.)
- Backend routers: auth, customers, points, wallet, coupons, pos_coupons, pos_loyalty, feedback, whatsapp, pos, pos_reports, migration, analytics, scan, menu, suggestions, invoices, campaigns
- APScheduler: daily loyalty jobs + campaign processing
- POS request logging middleware
- AWS S3 integration
- WhatsApp/Authkey integration

## Env Variables Set (non-secret)
- MYGENIE_API_URL, MYGENIE_LOGIN_ENDPOINT, MYGENIE_PROFILE_ENDPOINT, MYGENIE_CRM_TOKEN_ENDPOINT
- AUTHKEY_API_URL, AUTHKEY_TEMPLATES_URL, AUTHKEY_SYNC_URL
- META_GRAPH_API_URL, FRONTEND_URL, CRM_EXTERNAL_URL
- CAMPAIGN_SCHEDULER_ENABLED=false, CAMPAIGN_TIMEZONE=Asia/Kolkata
- POS_REQUEST_LOGGING_* vars
- AWS_S3_BUCKET=mygenie-prod, AWS_S3_REGION=ap-south-1
- PUBLIC_BACKEND_URL, META_APP_ID, CRM_TEMPLATES_ALLOWED_RESTAURANT_IDS=510

## Secrets Set
- JWT_SECRET ✓
- AWS_ACCESS_KEY_ID ✓
- AWS_SECRET_ACCESS_KEY ✓
- AUTHKEY_WEBHOOK_SECRET ✓
- MONGO_URL — platform-managed (preview: local; production: needs production MongoDB URL)

## Critical Note
- Production MONGO_URL must point to: mongodb://mygenie_admin:***@52.66.232.149:27017/mygenie
- DB_NAME must be: mygenie
- These should be configured via deployment secrets before going live

## Status
- Preview: Running ✓ (login page loads)
- Production: Pending deployment
