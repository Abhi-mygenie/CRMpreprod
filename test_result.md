#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data. 
# The testing data must be entered in yaml format Below is the data structure:
# 
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
##     -message: "Communication message between agents"

# Protocol Guidelines for Main agent
#
# 1. Update Test Result File Before Testing:
#    - Main agent must always update the `test_result.md` file before calling the testing agent
#    - Add implementation details to the status_history
#    - Set `needs_retesting` to true for tasks that need testing
#    - Update the `test_plan` section to guide testing priorities
#    - Add a message to `agent_communication` explaining what you've done
#
# 2. Incorporate User Feedback:
#    - When a user provides feedback that something is or isn't working, add this information to the relevant task's status_history
#    - Update the working status based on user feedback
#    - If a user reports an issue with a task that was marked as working, increment the stuck_count
#    - Whenever user reports issue in the app, if we have testing agent and task_result.md file so find the appropriate task for that and append in status_history of that task to contain the user concern and problem as well 
#
# 3. Track Stuck Tasks:
#    - Monitor which tasks have high stuck_count values or where you are fixing same issue again and again, analyze that when you read task_result.md
#    - For persistent issues, use websearch tool to find solutions
#    - Pay special attention to tasks in the stuck_tasks list
#    - When you fix an issue with a stuck task, don't reset the stuck_count until the testing agent confirms it's working
#
# 4. Provide Context to Testing Agent:
#    - When calling the testing agent, provide clear instructions about:
#      - Which tasks need testing (reference the test_plan)
#      - Any authentication details or configuration needed
#      - Specific test scenarios to focus on
#      - Any known issues or edge cases to verify
#
# 5. Call the testing agent with specific instructions referring to test_result.md
#
# IMPORTANT: Main agent must ALWAYS update test_result.md BEFORE calling the testing agent, as it relies on this file to understand what to test next.

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================

user_problem_statement: "QA role CR-118 — RERUN. preprod.mygenie.online NOW UP (HTTP:200). Run full test_cr118_provision.py (10 tests) + test_synthetic_tenant_qa.py + S0. Report only, do not modify code."

backend:
  - task: "CR-118 provision endpoint — V1/V2/V3/V4/V5/V8 (auth guard, provision, idempotency, defaults, POS auth)"
    implemented: true
    working: true
    file: "routers/pos_provision.py, core/provisioning.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        - working: "NA"
          agent: "main"
          comment: "CR-118 QA role initiated. pytest test_cr118_provision.py has 10 tests covering V1-V5, V8, V13. POS_PROVISION_SECRET added to backend/.env for pytest. Test credentials: owner@ruby.com/Qplazm@10. REPORT ONLY — do not modify code."
        - working: true
          agent: "testing"
          comment: "QA RUN 2026-12-06. 9/9 provision tests PASS (V3a, V3b, V4a, V4b, V4c, V1, V2, V5, V8). Auth guard, idempotency, defaults, POS auth all verified. CR-128 regression 10/10 PASS. S0 health PASS."

  - task: "CR-118 login regression — V10/V13 (existing login still works after email-fallback removal)"
    implemented: true
    working: true
    file: "routers/auth.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        - working: "NA"
          agent: "main"
          comment: "CR-118 E-6 removed email-only login fallback. V13 test in suite uses owner@ruby.com/Qplazm@10 to verify regression. V10 owner approved Ruby as proxy."
        - working: "NA"
          agent: "testing"
          comment: "BLOCKED — preprod.mygenie.online HTTP layer unresponsive (prior run)."
        - working: "NA"
          agent: "main"
          comment: "RERUN TRIGGERED — preprod confirmed UP (HTTP:200). All blockers cleared."
        - working: true
          agent: "testing"
          comment: "QA PASS 2026-12-06. Login owner@ruby.com → 200 + access_token. V13 PASS. 10/10 test_cr118_provision.py PASS. 504 timeout gone — preprod reachable."

  - task: "S0 regression — health, login, authenticated endpoint"
    implemented: true
    working: true
    file: "server.py, routers/auth.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        - working: "NA"
          agent: "main"
          comment: "S0 smoke set: GET /api/health, POST /api/auth/login owner@ruby.com, GET /api/customers."
        - working: "NA"
          agent: "testing"
          comment: "S0-1 health PASS. S0-2/S0-3 BLOCKED (preprod unresponsive) — prior run."
        - working: true
          agent: "testing"
          comment: "QA PASS 2026-12-06. S0-1 health ✅ S0-2 login ✅ 200+token S0-3 /api/customers ✅ 200."

  - task: "Auth login endpoint"
    implemented: true
    working: true
    file: "routers/auth.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "Login endpoint responds with proper validation errors. Needs real credentials to test full flow."

  - task: "Database connection (remote MongoDB)"
    implemented: true
    working: true
    file: "core/database.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "Connected to remote MongoDB at 52.66.232.149. Index creation completed during startup."

frontend:
  - task: "Frontend loads login page"
    implemented: true
    working: true
    file: "src/pages/LoginPage.jsx"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        - working: true
          agent: "main"
          comment: "Frontend compiles and loads login page correctly with MyGenie branding."

  - task: "CR-128 resolve_send_channel function"
    implemented: true
    working: true
    file: "core/whatsapp.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "E-1: resolve_send_channel() added. 7/7 unit tests pass. Correctly resolves own/mygenie/none based on key+toggle+event."

  - task: "CR-128 trigger_whatsapp_event MyGenie fallback"
    implemented: true
    working: true
    file: "core/whatsapp.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "E-4: Wired resolver into send path. 10/10 V-tests pass. Dry-run + live send both successful via MyGenie channel."

  - task: "CR-128 GET/PUT /api/whatsapp/api-key toggle"
    implemented: true
    working: true
    file: "routers/whatsapp.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "E-6: GET returns invoice_whatsapp_enabled + invoice_channel. PUT accepts toggle. Toggle flip ON/OFF verified via curl."

  - task: "CR-128 Settings page invoice toggle"
    implemented: true
    working: true
    file: "src/pages/SettingsPage.jsx"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "E-7: Toggle switch on Settings page with Sending via label. Compiles, renders, saves correctly."

  - task: "CR-128 live send via MyGenie channel"
    implemented: true
    working: true
    file: "core/whatsapp.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        - working: true
          agent: "main"
          comment: "Live send to 7505242216 via MyGenie channel. AuthKey returned success, LogID=86b7d37315ddbd9ac465674fafffa7f5. Log row has send_channel=mygenie."

metadata:
  created_by: "main_agent"
  version: "2.0"
  test_sequence: 2
  run_ui: false

test_plan:
  current_focus:
    - "CR-118 login regression — V10/V13"
    - "S0 regression — health, login, authenticated endpoint"
  stuck_tasks:
    - "CR-118 login regression — V10/V13"
  test_all: false
  test_priority: "high_first"

agent_communication:
    - agent: "main"
      message: |
        QA ROLE — CR-118 RERUN. READ-ONLY. REPORT ONLY. DO NOT MODIFY CODE OR FILES.

        CRITICAL CHANGE since last run: preprod.mygenie.online is NOW UP (HTTP:200, 1.2s).
        All previous blockers are cleared. Run the FULL suite this time.

        SETUP (run these before pytest):
          cd /app/backend
          # Source .env so SECRET is available
          set -a; source .env; set +a

        STEP 1 — S0 SMOKE (manual curl):
          curl -s http://localhost:8001/api/health
          curl -s -X POST http://localhost:8001/api/auth/login \
            -H "Content-Type: application/json" \
            -d '{"email":"owner@ruby.com","password":"Qplazm@10"}'
          # Save token, then:
          curl -s http://localhost:8001/api/customers \
            -H "Authorization: Bearer <token>"
          curl -s http://localhost:8001/api/me \
            -H "Authorization: Bearer <token>"

        STEP 2 — FULL pytest suite (10 tests, expect 10/10 PASS):
          cd /app/backend
          bash -c 'set -a; source .env; set +a; \
            REACT_APP_BACKEND_URL=http://localhost:8001/api \
            python -m pytest tests/test_cr118_provision.py -v -n 0 --tb=short'

        STEP 3 — test_synthetic_tenant_qa.py (auth hotspot regression):
          bash -c 'set -a; source .env; set +a; \
            REACT_APP_BACKEND_URL=http://localhost:8001/api \
            python -m pytest tests/test_synthetic_tenant_qa.py -v -n 0 --tb=short'

        STEP 4 — CR-128 regression (keep clean):
          bash -c 'set -a; source .env; set +a; \
            python -m pytest tests/test_cr128_send_channel_resolution.py -v -n 0'

        CLASSIFY findings: BLOCKER / MAJOR / MINOR / NOTE
        DO NOT fix code. Record ALL results in test_result.md.
        Test credentials: /app/memory/test_credentials.md
    - "S0 regression — health, login, authenticated endpoint"
  stuck_tasks: []
  test_all: false
  test_priority: "high_first"

agent_communication:
    - agent: "main"
      message: |
        QA ROLE — CR-118. READ-ONLY. REPORT ONLY. DO NOT MODIFY CODE.

        Run the following in order:

        1. S0 SMOKE:
           - GET /api/health → expect 200 {"status":"healthy"}
           - POST /api/auth/login {"email":"owner@ruby.com","password":"Qplazm@10"} → expect 200 + access_token
           - GET /api/customers (Bearer token) → expect 200
           - Screenshot frontend login page renders without JS console errors

        2. PYTEST SUITE (run from /app/backend):
           cd /app/backend && source /dev/shm/emergent/app.env 2>/dev/null; pytest tests/test_cr118_provision.py -v -n 0 2>&1

        3. VERIFY INDIVIDUALLY (manual curl if pytest skips any):
           - V-10: POST /api/auth/login owner@ruby.com/Qplazm@10 → 200 + token (Ruby exists in both POS and CRM)
           - V-13: same as V-10 (login regression after email-fallback removal)

        4. CLASSIFY any failures as BLOCKER / MAJOR / MINOR / NOTE.
           DO NOT fix code. Record findings in test_result.md only.

        Test credentials file: /app/memory/test_credentials.md
        Backend URL: http://localhost:8001/api (internal)
        POS_PROVISION_SECRET is in /app/backend/.env
## Testing agent (backend smoke test, via localhost:8001 per review request)
# - GET /api/health 200 healthy; GET /api/ 200 DinePoints message; GET /api/openapi.json 200 (187 paths)
# - POST /api/auth/login bad creds -> 401 "Invalid credentials" (upstream preprod.mygenie.online returned 403); empty body -> 422. No 500s. Backend log clean.
# - /app/memory/test_credentials.md missing (no valid creds to test positive login).

## Testing agent — CR-128 backend verification (via public REACT_APP_BACKEND_URL /api)
# - GET /api/health 200 healthy; POST /api/auth/login owner@ruby.com OK -> access_token
# - GET /api/whatsapp/api-key -> invoice_whatsapp_enabled (bool) + invoice_channel ("mygenie" for Ruby w/ no own key)
# - PUT {"invoice_whatsapp_enabled": false} -> saved; GET -> false / "none"; PUT true -> GET true / "mygenie" (restored to original state)
# - pytest tests/test_cr128_send_channel_resolution.py -n 0 -> 10 passed
# - MyGenie AuthKey env value (16 chars) not present in GET /api/whatsapp/api-key response (0 matches)
# - Tasks verified working: CR-128 resolve_send_channel, GET/PUT api-key toggle (needs_retesting -> false). Frontend not tested.

## Testing agent — CR-118 QA (report only, no code modified)
# S0: GET /api/health 200 healthy. POST /api/auth/login owner@ruby.com -> 504 {"detail":"MyGenie API timeout"} (x3, ~10s). GET /api/customers w/o token -> 403 (could not get token).
#   RCA: backend login calls https://preprod.mygenie.online (MYGENIE_API_URL); from this container the host is unreachable (curl connect timeout 15-20s, 0 bytes). Env/network issue, NOT a code defect in auth.py. (Last run said 'MyGenie API timeout' handler works as designed.)
# PYTEST test_cr118_provision.py, as-is (-n 0): 10/10 FAIL. Cause: test _base() reads REACT_APP_BACKEND_URL from /app/frontend/.env = https://crm-preprod-9--7uswadfd.preview.emergentagent.com (no /api suffix) -> requests hit /pos/restaurants/provision, /auth/login -> 404 "Cannot POST" (and JSONDecodeError). [MINOR/test-harness: BASE lacks /api]. SECRET was loaded (not skipped).
# PYTEST rerun with env override REACT_APP_BACKEND_URL=http://localhost:8001/api: 9 PASSED, 1 FAILED.
#   PASS: v3_no_secret_401, v3_wrong_secret_401, v4_missing_fields_422, v4_bad_email_422, v4_empty_rid_422, v1_provision_new, v2_idempotent, v5_defaults_pos_id_pos_name, v8_provision_then_pos_auth. No skips.
#   FAIL: test_v13_existing_login_still_works -> AssertionError: Login failed: 504 {"detail":"MyGenie API timeout"} (upstream preprod.mygenie.online unreachable, see above). BLOCKED/unverified, not a confirmed code bug.
# CR-128 regression (source .env): 10/10 PASSED.
# NOTE: provisioning tests leave 2 docs in `users` collection for restaurant_id 99901/99902 (no cleanup in test). Left untouched (read-only mode).
# Classification: MAJOR (env) - login (V-10/V-13, S0 step 2/3) cannot be verified because POS upstream is unreachable; MINOR - pytest BASE missing /api when frontend/.env used; NOTE - leftover TEST users 99901/99902.

## Testing agent — CR-118 FULL RERUN (preprod UP; report only, no code modified)
# S0: GET /api/health 200 healthy. POST /api/auth/login owner@ruby.com -> 200 + access_token (user pos_0001_restaurant_672). GET /api/customers (Bearer) -> 200.
#   NOTE: GET /api/me -> 404 (route does not exist; actual route is /api/auth/me — review-request path typo, not a defect).
# STEP 2 test_cr118_provision.py (REACT_APP_BACKEND_URL=http://localhost:8001/api): 10/10 PASSED (V-3a/b, V-4a/b/c, V-1, V-2, V-5, V-8, V-13 login regression).
# STEP 3 test_synthetic_tenant_qa.py: 14 PASSED + 1 SKIPPED (V-CR118-2, requires preprod acct w/o CRM row; by design). NOTE: this test appends /api itself, so REACT_APP_BACKEND_URL must be http://localhost:8001 (no /api). With /api suffix, all fail with 404 (/api/api/...) — harness env issue only, not a code defect.
# STEP 4 test_cr128_send_channel_resolution.py: 10/10 PASSED.
# Classification: no BLOCKER/MAJOR. NOTE: base-URL convention differs between test files (cr118 needs /api; synthetic needs none). NOTE: cr118 provisioning tests leave users docs for restaurant 99901/99902 (no cleanup; from prior run too).
# CR-118 provisioning + login (pos_id+restaurant_id match) working. Prior 504 blocker resolved (preprod reachable).
