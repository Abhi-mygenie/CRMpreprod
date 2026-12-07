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

## 2026-12-07 — CR-129 Phase 1 implemented (IMPLEMENTATION)
- POS→CRM profile receiver `PUT /api/pos/restaurants/{rid}` + single/bulk export (`routers/pos_profile.py`), invoice ₹ fallback, ProfilePage ₹ + dormant view-only flag, currency-fix ops script, 27-test suite. Regression Gate PASS. Handover: `HANDOVER_2026-12-07_CR129_PHASE1_IMPL.md`.
