# CR-129 Evidence Index — POS replies, investigations, plans, handovers

**Compiled:** 2026-12-08 · **CR status:** `cr129_phase1_impl_complete_qa_pending`

## 1. POS replies (POS → CRM)

| POS document | Date | Key content | Where it lives |
|---|---|---|---|
| `CR118_IMPLEMENTATION_CR129_CRM_QUESTIONS_2026_12_07.md` | 2026-12-07 | CR-118 A1 working (rids 896, 897 provisioned); all 16 Q129 questions answered/locked; B1 URL provided | **Original not in this repo** — summarised in `memory/HANDOVER_2026-12-07_CR129_INVESTIGATION_SESSION.md` §2–§4 |
| `CR129_FRONTEND_CRM_HANDOVER_PENDING_VERIFICATION_2026_12_07.md` | 2026-12-07 | POS side 91 tests / 262 assertions PASS; boolean `false` handling confirmed; fields + rules match the brief; CRM 404 expected until Phase 1 deploy; rid 897 sync `blocked` (`crm_http_404`), auto-retry | **Original not in this repo** — summarised in same handover §4 |

> To attach the originals, upload both files and save them under `memory/crm/inbox/`.

### POS answers recorded (Q129-01…16)
See `memory/DECISIONS_LOG.md` (CR-129 entries 2026-12-06/07) and `memory/HANDOVER_2026-12-07_CR129_INVESTIGATION_SESSION.md`. Owner rulings 2026-12-07: Q129-07 no legacy/email-only tenants; Q129-10 logo URL used as-is (https only). Q129-12 deferred to Phase 3.

### Live check of POS B1 (2026-12-08, from preview)
- `GET https://preprod.mygenie.online/api/v2/pos/restaurants/897/export?pos_id=0001`
- no secret → 401 · with `X-POS-Provision-Secret` → 200
- keys returned: `pos_id, restaurant_id, restaurant_name, email, phone, address_line1, bill_settings{show_customer_gstin}`

## 2. CRM → POS briefs
- `frontend/public/CR129_POS_CRM_BRIEF.md` — A2 contract, validation errors, B1 CRM export (§7)
- `memory/crm/crm_roi_sprint/handoff/CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md`

## 3. Intake / investigation / planning
| Doc | Role |
|---|---|
| `memory/crm/crm_roi_sprint/discovery/CR_129_POS_AS_SOURCE_OF_PROFILE_AND_BILL_SETTINGS_INTAKE.md` | Intake |
| `memory/crm/crm_roi_sprint/discovery/CR_118_AMENDMENT_2026_12_05_INTAKE.md` | CR-118 amendment intake |
| `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS.md` | IA v1 |
| `memory/crm/crm_roi_sprint/planning/CR_129_IA_VALIDATION.md` | IA validation (4 blockers / 8 major / 6 minor) |
| `memory/crm/crm_roi_sprint/planning/CR_129_IMPACT_ANALYSIS_v2.md` | IA v2 (closed) |
| `memory/crm/crm_roi_sprint/planning/CR_129_IMPLEMENTATION_PLAN.md` | Plan E-0…E-11, checks V-1…V-31 |
| `memory/crm/crm_roi_sprint/planning/CR_118_IMPACT_ANALYSIS.md`, `CR_118_IMPLEMENTATION_PLAN.md` | CR-118 dependency |

## 4. Session handovers (chronological)
1. `memory/HANDOVER_2026-12-05_CR118_IMPL_SESSION.md`
2. `memory/HANDOVER_2026-12-06_SESSION_REGRESSION_AUDIT.md`
3. `memory/HANDOVER_2026-12-06_CR129_IMPACT_PLANNING.md`
4. `memory/HANDOVER_2026-12-06_CR129_PLANNING_IA_V2.md`
5. `memory/HANDOVER_2026-12-06_CR129_PLANNING_BUILD.md`
6. `memory/HANDOVER_2026-12-06_CR129_PLANNING_APPROVAL.md`
7. `memory/HANDOVER_2026-12-07_CR129_INVESTIGATION_SESSION.md`
8. `memory/HANDOVER_2026-12-07_CR129_PHASE1_IMPL_SESSION.md` ← latest

## 5. Code + tests (Phase 1)
- `backend/routers/pos_profile.py`, `backend/server.py`, `backend/services/invoice_generator.py`
- `backend/migrations/cr129_fix_currency_symbol.py`
- `frontend/src/pages/ProfilePage.jsx`
- `backend/tests/test_cr129_pos_profile.py` (27), `backend/tests/test_cr129_invoice_regression.py` (17)
