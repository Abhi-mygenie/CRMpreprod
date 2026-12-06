# MyGenie CRM – PRD

## Source
- Repo: https://github.com/Abhi-mygenie/CRMpreprod.git (branch: main)
- Deployed as-is, no code edits

## Architecture
- **Backend**: FastAPI on port 8001, 20+ routers (auth, customers, campaigns, whatsapp, pos, invoices, loyalty, wallet, coupons, analytics, etc.)
- **Frontend**: React (CRA + CRACO) on port 3000, full CRM UI with login, dashboard, and restaurant management pages
- **Database**: MongoDB (local for preview; remote for production via MONGO_URL secret)

## Environment Variables Set

### Backend (.env)
- MONGO_URL – platform-managed (local MongoDB for preview)
- DB_NAME=mygenie
- JWT_SECRET – set via secrets panel
- AUTHKEY_WEBHOOK_SECRET – set via secrets panel
- AWS_ACCESS_KEY_ID – set via secrets panel
- AWS_SECRET_ACCESS_KEY – set via secrets panel
- AWS_S3_BUCKET=mygenie-prod, AWS_S3_REGION=ap-south-1
- MYGENIE_API_URL, login/profile/token endpoints configured
- AUTHKEY_API/TEMPLATES/SYNC URLs configured
- META_GRAPH_API_URL, META_APP_ID configured
- CAMPAIGN_SCHEDULER_ENABLED=false
- POS_REQUEST_LOGGING_ENABLED=false

### Frontend (.env)
- REACT_APP_BACKEND_URL – platform-managed (preview URL)

## What's Been Implemented
- 2026-12-06: Full CRM repo deployed from GitHub into /app
  - Backend: server.py + all routers, models, services, core synced
  - Frontend: full src/ and public/ synced
  - All env variables configured
  - Python packages installed (weasyprint, reportlab, qrcode, openpyxl, APScheduler, aiohttp, pytest-asyncio)
  - Memory and data directories synced from repo

## Notes
- For production: set MONGO_URL to your remote MongoDB Atlas URL via Secrets panel before publishing
- Login uses MyGenie preprod API (https://preprod.mygenie.online) for auth
