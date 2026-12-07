# Test Credentials
# Agent writes here when creating/modifying auth credentials (admin accounts, test users).
# Testing agent reads this before auth tests. Fork/continuation agents read on startup.

## Ruby (staff login, owner-confirmed test tenant)
- email: owner@ruby.com
- password: Qplazm@10
- login: POST /api/auth/login (SSO pass-through to MyGenie)

## POS provision / profile (CR-118, CR-129)
- header X-POS-Provision-Secret = env POS_PROVISION_SECRET (never stored here)
- synthetic tenants: 99901, 99902 (CR-118), 99929 (CR-129)
