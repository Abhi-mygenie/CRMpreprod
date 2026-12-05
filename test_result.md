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

user_problem_statement: "Deploy MyGenie CRM (CRMpreprod repo) - set up environment with real credentials, validate backend health and API endpoints"

backend:
  - task: "Backend health check endpoint"
    implemented: true
    working: true
    file: "server.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
        - working: true
          agent: "main"
          comment: "Backend .env populated with real credentials from frontend .env. Backend starts cleanly, MongoDB connected, health endpoint returns healthy, scheduler running."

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
    - "CR-128 resolve_send_channel function"
    - "CR-128 trigger_whatsapp_event MyGenie fallback"
    - "CR-128 GET/PUT /api/whatsapp/api-key toggle"
    - "CR-128 Settings page invoice toggle"
  stuck_tasks: []
  test_all: false
  test_priority: "high_first"

agent_communication:
    - agent: "main"
      message: "CR-128 E-0 through E-9 implemented. All 10 pytest tests pass. Live send verified. Please test: (1) health check, (2) login with owner@ruby.com/Qplazm@10, (3) GET /api/whatsapp/api-key returns invoice_whatsapp_enabled + invoice_channel, (4) PUT toggle flip, (5) pytest tests/test_cr128_send_channel_resolution.py -n 0. Test credentials in /app/memory/test_credentials.md."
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
