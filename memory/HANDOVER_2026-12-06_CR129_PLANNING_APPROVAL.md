# HANDOVER — CR-129 PLANNING: explain the plan to the owner and request implementation approval

**Date:** 2026-12-06 · **To:** PLANNING agent (next session) · **Mode:** READ-ONLY
**Governance:** `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` — run PRE-FLIGHT, choose the **PLANNING** role
**Status:** `cr129_planning_plan_owner_approval_pending` · **Branch:** `main` (verify sha)
**Supersedes:** `HANDOVER_2026-12-06_CR129_PLANNING_IA_V2.md` (its job, writing IA v2 + the plan, is DONE)

---

## 1. Your job

1. Run pre-flight and the read-only probes (§4).
2. **Explain the complete plan to the owner in plain English** (§5 script). Re-check that the line refs in the plan still match the code.
3. Ask the owner to confirm **P-1…P-5** and give an **"approved"** for Phase 1 (E-0…E-7).
4. When the owner says "approved", raise a **MODE TRANSITION REQUEST (READ-ONLY → WRITE)** and hand over to IMPLEMENTATION.

Do NOT write code, tests or migrations. Do NOT write to Mongo. Do NOT re-open any locked ruling (§3).

## 2. Read in order

1. `crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS_v2.md` (rules R-1…R-13, choices P-1…P-5)
2. `crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md` (E-0…E-11, V-1…V-35, regression gate)
3. `crm/crm_roi_sprint/planning/CR_129_IA_VALIDATION.md` §7–§8 (owner rulings)
4. DECISIONS_LOG, the last 5 CR-129 entries (2026-12-06)

## 3. Locked (do not re-ask)

- AC-3: non-empty overwrites; `""` / `null` / missing preserve; nothing is ever cleared.
- Links are in Phase 1.
- Lookup is `(pos_id, restaurant_id)`. Identity fields can't be updated.
- Currency `₹` everywhere, plus a fix for the 4 `"Rs."` docs.
- 4 date formats.
- Bulk export allowed.
- Q3 HOLD: the view-only page is released on the switch date.
- G-8…G-18 rulings.
- Owner exception: no FE test framework (screenshot/testing agent instead).

## 4. ⚠️ CURL / API PROBES — run these before explaining (all READ-ONLY)

```bash
API=$(grep REACT_APP_BACKEND_URL /app/frontend/.env | cut -d= -f2)   # already ends in /api

# P-A  backend health
curl -s localhost:8001/api/health

# P-B  upstream preprod (Ruby login + S0 depend on it)
curl -s --max-time 8 -o /dev/null -w "preprod HTTP:%{http_code}\n" https://preprod.mygenie.online/

# P-C  CR-129 routes must NOT exist yet (expect only /pos/restaurants/provision)
curl -s localhost:8001/openapi.json | python3 -c "import sys,json;print([p for p in json.load(sys.stdin)['paths'] if 'restaurants' in p])"

# P-D  CR-118 secret guard still works — NO secret header, so nothing is created (expect 401)
curl -s -o /dev/null -w "provision no-secret HTTP:%{http_code}\n" -X POST "$API/pos/restaurants/provision" -H "Content-Type: application/json" -d '{"restaurant_id":"x","restaurant_name":"x","email":"x@x.com"}'

# P-E  future PUT path not live yet (expect 404/405)
curl -s -o /dev/null -w "PUT /pos/restaurants/99929 HTTP:%{http_code}\n" -X PUT "$API/pos/restaurants/99929" -H "Content-Type: application/json" -d '{}'

# P-F  /auth/me does not return the links (supports P-4). Use Ruby creds from test_credentials.md / env; NEVER print the password
EMAIL=$(grep -m1 CRM_TEST_OWNER_EMAIL /app/backend/.env | cut -d= -f2); PW=$(grep -m1 CRM_TEST_OWNER_PASSWORD /app/backend/.env | cut -d= -f2)
TOKEN=$(curl -s -X POST "$API/auth/mygenie-login" -H "Content-Type: application/json" -d "{\"email\":\"$EMAIL\",\"password\":\"$PW\"}" | python3 -c "import sys,json;print(json.load(sys.stdin).get('access_token',''))")
curl -s "$API/auth/me" -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json;d=json.load(sys.stdin);print('links in /me:',[k for k in d if k.endswith('_link')]);print('currency:',(d.get('bill_settings') or {}).get('currency_symbol'))"
```

**Expected results:**
- P-A healthy
- P-B 200 (if it times out, S0 is blocked and you should tell the owner; this is NOT a CR-129 defect)
- P-C `['/api/pos/restaurants/provision']`
- P-D 401
- P-E 404 or 405
- P-F `links in /me: []`

**DB read-only check (Mongo read, no writes):** count docs with `bill_settings.currency_symbol == "Rs."` (2026-12-06 UAT = 4: 689, 523, 634, 665), and count docs with no `bill_settings` (44 of 49).

**🚫 FORBIDDEN in PLANNING:**
- `POST /pos/restaurants/provision` **with** the secret (creates a tenant = DB write)
- any PUT with the secret
- running `cr129_fix_currency_symbol.py`
- These belong to IMPLEMENTATION (E-0 / E-6).

## 5. Plain-English explanation script for the owner

**What CR-129 does:** POS becomes the only place a restaurant edits its name, address, tax numbers, logo, invoice look and review/Instagram/e-invoice/feedback links. POS sends each change to CRM. CRM saves its own copy, so invoices, campaigns and WhatsApp keep working fast without calling POS.

**Golden rule:** if POS sends a value, CRM saves it. If POS sends nothing, a blank or null, CRM keeps what it already has. POS can never wipe a field.

**Phase 1 (build now; goes live after CR-118 is in production):**

| Step | Plain English |
|---|---|
| E-0 | Write the tests first: 27 automatic checks on a fake test restaurant (never Ruby). |
| E-1 | New "door" for POS to send updates. Checks the shared secret, checks every value (GSTIN, PAN, colours, dates, on/off switches, https logo, email) and rejects bad ones with a clear message. Fills sensible defaults (₹, date format, colours, footer phone). Records "updated by POS" plus the time. |
| E-2 | New export doors (one restaurant, or all) so POS can import what CRM has today. Returns only business fields, never API keys or passwords. |
| E-3 | Plug the new doors into the server (2 lines). |
| E-4 | Invoices show ₹ instead of "Rs." when no currency is set (2 lines). |
| E-5 | The profile page defaults to ₹, and "Rs." is removed from the list. |
| E-6 | One-time fix: the 4 restaurants still on "Rs." get ₹. It shows the list first; changing them needs your OK each time it runs. |
| E-7 | The view-only profile page is built but **switched off**. When switched on: a "Managed in POS" banner, every field locked, no Save/Upload buttons. It stays off until the switch date. |

**Phase 2 (waiting on POS):** E-8, a check that compares POS data with CRM data for every restaurant. Needs POS's profile-lookup API (B1).

**Phase 3 (switch date, then cleanup):**
- E-9: stop copying profile data at login, and turn on view-only.
- E-10: after the comparison is clean, remove CRM's old edit/upload endpoints and tidy the page.
- E-11: delete the comparison script.

**Safety net:** after every change, run health + Ruby login + the customers list. Before Phase 1 is done: 5 test suites (new CR-129 suite, invoice 13/13, CR-118 10/10, CR-128 10/10, synthetic 14+1 skip), plus a screenshot of the profile page.

**Risks the owner should know:**
- Ruby login depends on the preprod server being up.
- The 4 "Rs." restaurants show a blank currency box until E-6 runs (their invoices still print fine).
- Test runs create a fake tenant 99929 in UAT (same practice as CR-118).

## 6. Questions to ask the owner (exactly these)

1. Confirm **P-1**: CRM finds a restaurant by POS ID (default "0001") plus restaurant ID.
2. Confirm **P-2**: if POS sends POS ID or restaurant ID in an update, CRM ignores them (doesn't reject the update).
3. Confirm **P-3**: "hold" is done with an on/off setting; release means switching it on and redeploying on the switch date.
4. Confirm **P-4**: the 4 links are not shown on the profile page in Phase 1 (possible later follow-up).
5. Confirm **P-5**: tests use the fake restaurant 99929, never Ruby.
6. **"Approved" to start IMPLEMENTATION of Phase 1 (E-0…E-7)?** Note: E-6 still needs a separate OK when it is run.

## 7. On "approved"

- Log the owner's words verbatim in DECISIONS_LOG.
- Set status `cr129_impl_phase1_approved`; update register row 83 + dashboard.
- Raise a MODE TRANSITION REQUEST (READ-ONLY → WRITE).
- Write `HANDOVER_<date>_CR129_IMPLEMENTATION_PHASE1.md`: start at E-0, follow the plan line refs, and re-check each one before editing.

## 8. Separate items (not CR-129)

- **F-1:** test password hard-coded in 10 `backend/tests/*.py` files plus a fallback in `conftest.py`. Fix via the REGRESSION role.
- **Mask setting:** add `x-pos-provision-secret` to `POS_REQUEST_LOGGING_MASK_HEADERS`. A DEPLOYMENT config change.
- **CR-118 + CR-128:** production deploy, then the CR-128 E-9 seed.
