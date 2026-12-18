# HANDOVER — CR-129 Investigation + Evidence Session

**Date:** 2026-12-07
**Role held:** INVESTIGATION (READ-ONLY throughout)
**Branch:** main @ 10be123
**Code edits made:** NONE
**Mongo writes:** NONE
**Status at session close:** `cr129_planning_plan_owner_approval_pending` → all conflicts resolved → **Phase 1 and Phase 2 unlocked for implementation**

---

## 1. What happened this session

### A. System prompt read + role selected
- Read `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md` (v0.2)
- Chose **INVESTIGATION** role (READ-ONLY) for the full session

### B. CR-118 freeze status confirmed
- Status: `cr118_qa_pass_deploy_pending` — regression gate PASSED 2026-12-06
- `test_cr118_provision.py` 10/10 · `test_synthetic_tenant_qa.py` 14/14+1skip · `test_cr128` 10/10 · S0 PASS
- **Decision: no additional regression testing needed before UAT deploy**
- Ready to deploy alongside CR-128

### C. CR-129 planning handover read
- Read `HANDOVER_2026-12-06_CR129_PLANNING_APPROVAL.md` (from branch 20261206-153058)
- Confirmed: IA closed, IA v2 written, Implementation Plan (E-0…E-11) written, all 6 planning Qs answered
- Awaiting owner "approved" to start Phase 1

### D. POS backend document validated (`CR118_IMPLEMENTATION_CR129_CRM_QUESTIONS_2026_12_07.md`)
- POS confirmed CR-118 A1 working: restaurant 896 and 897 verified against `crm.mygenie.online`
- POS proposed 16 questions (Q129-01…Q129-16) — all locked this session (see §2)
- POS Section 8 data rules confirmed aligned with CRM plan R-1…R-13
- Phase 2 E-8 previously BLOCKED → **UNBLOCKED**: POS B1 URL confirmed

### E. All 16 questions locked
Full table in `DECISIONS_LOG.md` (see §2 below). Two final rulings made this session:
- **Q129-07:** No legacy/email-only tenants (owner confirmed)
- **Q129-10:** No CRM-side logo revalidation — use POS URL as-is (owner confirmed)

### F. CRM-to-POS brief created
- `frontend/public/CR129_POS_CRM_BRIEF.md` — full A2+B1 contract, payload schema, validation rules, all 16 Q answers, rollout phases
- Accessible at: `https://crm.mygenie.online/CR129_POS_CRM_BRIEF.md` after deploy

### G. POS frontend document validated (`CR129_FRONTEND_CRM_HANDOVER_PENDING_VERIFICATION_2026_12_07.md`)
- POS side: 91 tests, 262 assertions — PASSED
- CRM side: 404 on A2 and B1 — **EXPECTED** (Phase 1 not built yet)
- All POS fields, validation rules and data rules match CRM plan exactly
- `show_customer_gstin=false` explicitly tested and confirmed by POS ✅
- Phase 2 E-8 B1 contract confirmed (see §3)

---

## 2. All 16 Q129 Questions — Final Lock Status

| Q | Question | Status | Decision/Source |
|---|---|---|---|
| Q129-01 | When will A2 be deployed? | ✅ Locked | Phase 1 E-1; ships with Phase 1 release |
| Q129-02 | Flat or nested payload? | ✅ Locked | CRM provides payload (see `CR129_POS_CRM_BRIEF.md`); POS to confirm mapping |
| Q129-03 | Omit/blank/null/bool rules | ✅ Locked | R-1/AC-3: nothing ever cleared |
| Q129-04 | Tenant selection | ✅ Locked | `(pos_id, restaurant_id)` lookup; `pos_id` default "0001" |
| Q129-05 | Same secret for A2+B1? | ✅ Locked | Yes — `_verify_provision_secret` from CR-118 |
| Q129-06 | Read-only export | ✅ Locked | E-2: single + bulk GET export, explicit allowlist |
| Q129-07 | Legacy tenants | ✅ Locked | **Owner confirmed 2026-12-07: no legacy/email-only tenants** |
| Q129-08 | A2 email (login vs business) | ✅ Locked | CRM uses SSO; email is business contact only, not auth credential |
| Q129-09 | Canonical bill settings source | ✅ Locked | Not a CRM gap — POS decides which printer is canonical |
| Q129-10 | Logo URL requirements | ✅ Locked | **Owner confirmed 2026-12-07: use POS URL as-is; `https://` check only** |
| Q129-11 | Historical invoice regeneration? | ✅ Locked | No — only future invoices; S3 PDFs never touched |
| Q129-12 | Versioning/retry ordering | 📝 Known gap — deferred to Phase 3 | POS also acknowledged: "known contract gap before Phase 3" |
| Q129-13 | Validation specifics | ✅ Locked | Date: 4 formats; ₹; bool; #RRGGBB; `{"message","field"}` |
| Q129-14 | New tenant loyalty+WA defaults | ✅ Locked | ALL OFF (CR-118 Q2 ruling) |
| Q129-15 | Who approves cutover | ✅ Locked | Owner approves V-31; switch date = owner decision |
| Q129-16 | Cutover rollback | ✅ Locked | Phase 3 concern: flip flag back + redeploy |

---

## 3. Phase 2 E-8 — POS B1 Contract (now known)

```
GET https://preprod.mygenie.online/api/v2/pos/restaurants/{restaurant_id}/export?pos_id=0001
Header: X-POS-Provision-Secret: <shared secret>
```

| Detail | Value |
|---|---|
| Auth | Same `X-POS-Provision-Secret` as CR-118/A2 |
| Missing/wrong secret | 401 |
| Response | Allowlisted profile — no `profile`/`sync` wrapper |
| Bulk export | **Single restaurant only** (no bulk B1 on POS side) |
| Credential exposure | No api_key, password, WhatsApp credentials |

**E-8 plan update needed:** Loop calls B1 once per tenant (single-restaurant only).

---

## 4. POS Evidence Summary (from two documents)

| POS Document | Key Finding |
|---|---|
| `CR118_IMPLEMENTATION_CR129_CRM_QUESTIONS_2026_12_07.md` | CR-118 A1 working (896+897 verified); 16 Q locked; B1 URL provided |
| `CR129_FRONTEND_CRM_HANDOVER_PENDING_VERIFICATION_2026_12_07.md` | 91 tests/262 assertions PASS; boolean false confirmed; all fields+rules match; CRM 404 is expected (not built yet) |

Restaurant 897 current POS state (pending CRM Phase 1 deploy):
```json
{
  "sync": { "status": "blocked", "last_error": "crm_http_404", "synced_at": null },
  "bill_settings": { "show_customer_gstin": false }
}
```
POS will retry automatically once CRM A2 is deployed and responding.

---

## 5. Phase Readiness (final)

| Phase | Steps | Status |
|---|---|---|
| **Phase 1** | E-0…E-7 | ✅ ALL INPUTS LOCKED — ready to implement |
| **Phase 2** | E-8 | ✅ UNBLOCKED — POS B1 URL+contract confirmed |
| **Phase 3** | E-9…E-11 | ❌ Locked — needs V-31 clean diff + owner switch date |

---

## 6. Next Agent — Resume Here

**Role:** IMPLEMENTATION Phase 1
**Mode:** WRITE (requires Mode Transition REQUEST — owner must approve first)

**Pre-flight checks:**
```bash
sudo supervisorctl status backend frontend
curl -s localhost:8001/api/health
grep "POS_PROVISION_SECRET" /app/backend/.env
cat /app/memory/test_credentials.md
```

**Start at E-0:**
- File: `backend/tests/test_cr129_pos_profile.py` (NEW)
- Pattern: copy `test_cr118_provision.py` header
- Fixture: synthetic tenant `restaurant_id="99929"`, `restaurant_name="CR129 Test"`, `email="cr129@test.local"`
- 27 tests to write (T-1…T-27)
- Self-test: all red/404 until E-1…E-3 built

**Plan file:** `memory/crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md`
**IA v2:** `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS_v2.md`
**POS brief:** `frontend/public/CR129_POS_CRM_BRIEF.md`

**After Phase 1 is deployed:** POS will retry restaurant 897's blocked patch automatically.

**E-8 update needed:** When writing the diff script, use single-restaurant B1 loop (not bulk).

---

## 7. CR-118 Deploy Reminder

Deploy CR-118 + CR-128 together (both `qa_pass_deploy_pending`).
CR-129 Phase 1 must be deployed to `crm.mygenie.online` for POS to test.
CR-129 Phase 1 go-live pre-req: **CR-118 live in production**.

---

## 8. Open Items (carry forward)

| # | Item | Owner | Action |
|---|---|---|---|
| O-1 | Owner "approved" for CR-129 Phase 1 | Owner | Say "approved" → Mode Transition REQUEST |
| O-2 | Deploy CR-118 + CR-128 | Deployment | DEPLOYMENT role |
| O-3 | E-8 single-restaurant loop | Implementation | Update when writing E-8 |
| O-4 | Q129-02 payload mapping confirmation | POS team | POS to confirm field mapping against `CR129_POS_CRM_BRIEF.md` |
| O-5 | Q129-12 versioning | Deferred | Phase 3 planning |
| O-6 | Switch date | Owner + POS | After V-31 clean |
| O-7 | test_credentials.md | EMPTY | Populate before any QA role |

---

*Code edits made this session: NONE*
*Unauthorized code changes: NONE*
*Mode held: READ-ONLY (INVESTIGATION) throughout*
