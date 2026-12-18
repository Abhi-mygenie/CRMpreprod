# Session Handover — 2026-11-02: CR-126 shipped to QA PASS; pre-Wave-A recheck required

**For**: next agent (any role) · **Language**: respond to the owner in English · **Control doc**: `/app/memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_ALPHA_v0_1.md` (owner selects the role)
**Environment**: React + FastAPI, connected to the **shared preprod MongoDB** (`MONGO_URL` / `DB_NAME=mygenie` in `/app/backend/.env`). Any write you make hits real outlet data. Use fake outlets (`user_id` like `cr126_qa_outlet`) and clean up afterwards.
**Owner rule from the original setup**: do NOT use the testing-agent subagent unless the owner asks. Use pytest and in-process Python scripts.

---

## 1. What was done this session (in order)

| # | Item | Outcome | Doc |
|---|---|---|---|
| 1 | Repo deploy + `.env` fix (`KeyError: MONGO_URL`) | Running | — |
| 2 | Verified BUG-041/042/043/044/045 already fixed in the codebase | Confirmed | — |
| 3 | **BUG-038** fix: customer sync dedup typo (`routers/customers.py` ~471/474) | Fixed | `final/BUG_038_FIX_REPORT.md` |
| 4 | DQ-1 batch re-investigation | Report | `investigations/INV_025_DQ1_BATCH_REINVESTIGATION_POST_CR124_CR479.md` |
| 5 | **CR-126** Intake (Indian landlines) | Q1 accept + tag, Q2 standalone before DQ-1, Q3 backfill in 085-B | `discovery/CR_126_INDIAN_LANDLINE_PHONE_SUPPORT_INTAKE.md` |
| 6 | CR-126 Impact Analysis + Implementation Plan | Approved | `planning/CR_126_IMPACT_ANALYSIS_AND_IMPLEMENTATION_PLAN.md` |
| 7 | **Plan recheck + live data probe** (CAFE 103, Palm House, global) | 9 gaps found; owner decided each one | `planning/CR_126_PLAN_RECHECK_ADDENDUM.md` |
| 8 | **CR-126 Implementation** (E1–E8, 8 files, `CR-126` markers, code only, no DB correction) | Code complete | `qa/CR_126_QA_HANDOVER.md` |
| 9 | **CR-126 QA** | **PASS 46/46** | `qa/CR_126_QA_REPORT.md` |

### CR-126: what changed in code
- `core/phone.py`: India validation accepts first digit 1–9 (mobile 6–9 or landline 1–5). New `classify_phone_type(digits, cc)` returns `"landline"` or `"mobile"`. `normalize_phone` still returns a 3-tuple.
- `models/schemas.py`: `Customer.phone_type: Optional[str] = None`.
- Write paths store `phone_type`:
  - `routers/pos.py`: W1 order auto-create, W2 payment webhook, W3 POS create, W4 POS update.
  - `routers/customers.py`: W8 sync create, W9 CRM create, W10 CRM update, W11 CSV classifier + payload, W12 QR registration.
  - `routers/scan.py`: W13 skip-otp.
- `core/whatsapp.py` `trigger_whatsapp_event`: returns None if `phone_type == "landline"`. The plan wrongly named this `send_event_message`; that has been corrected.
- `routers/campaigns.py`: the audience excludes landlines (send path and target count). The run doc has `landline_excluded`.
- Tests:
  - `tests/test_phone_normalize.py` (21 cases). `1234567890` is now `ok`, by owner decision.
  - `tests/manual/cr126_live_verify.py` (9 checks).
  - `tests/manual/cr126_qa_verify.py` (16 checks).
  - Both manual scripts use fake outlets and clean up after themselves.

### Owner decisions locked this session (see addendum §5–6 and DECISIONS_LOG)
1. Placeholder numbers (1000000001, 1010101010, 3265…) are **accepted as landline and linked** to the existing customer. No junk guard.
2. CAFE 103 `01772654157` (218 visits, ₹1.46L) stays stored with the leading 0. **The duplicate is accepted until DQ-1 Wave C.**
3. The WhatsApp skip uses the **stored tag only**. Old untagged landlines still get send attempts until Wave C.
4. **No extras**: direct-send / manual send / resend are not gated, the "reachable" counts are not adjusted, and there is no UI label.
5. **No backfill / DB correction in CR-126.** Verified: 0/346 (CAFE 103) and 0/313 (Palm House) records have `phone_type`.

### Not done / not deployed
- CR-126 is **not yet deployed to production** (owner smoke → deploy pending).
- 7 QA test customers on CAFE 103 (`restaurant_644`) from CR-124 QA are still present (e.g. `V2 UK Guest`, `Fir Hills`, `+44 7911123456`, `+1 1772654157`, a record with cc `+4479`).
- The owner smoke test of 14 previously shipped items (CR-069, CR-082, CR-076, …) is still pending. **CR-069 must be closed before Wave A** (same files).

---

## 2. Data facts from the probe (for Wave A/B/C planning)

| Metric | CAFE 103 (`pos_0001_restaurant_644`) | The Palm House (`pos_0001_restaurant_541`) |
|---|---|---|
| Customers | 346 | 313 |
| Landline after CR-126 | 4 (2 real Shimla, 2 junk) | 34 (≈0 real: ~17 placeholders, ~8 foreign mobiles typed without cc, keypad patterns) |
| Still invalid | 9 | 78 |
| Duplicate groups after normalization | 15 | 9 |
| Placeholder customers with orders | 2 (2 orders, ₹525) | 23 (330 orders, ₹1.94L — MARK 76, DORY 66, YVONNE 59) |
| Unlinked orders | 10,812 (all without mobile) | 12,256 (10,830 without mobile; 141 landline-like ₹92k) |
| Blank-phone "customer" | 2 small | 1 with 236 visits, ₹84.5k |

Global: 86 landline candidates across 15 tenants (restaurant_478 = 18, 675 = 6, 672 = 5, 699 = 5).

Pre-existing normalizer defects found (**not fixed, belong to DQ-1**):
- UK mobile typed `07763951845` has its 0 stripped and is stored as Indian mobile `7763951845` (Palm House).
- `+97548055447` is misparsed as cc `+9754`.

---

## 3. NEXT AGENT — mandatory recheck before Wave A starts

Do this first and report findings to the owner **before** writing any Wave A code. Flag anything that fails as an open issue.

| # | Check | How | Expected |
|---|---|---|---|
| R1 | CR-126 code still intact | `grep -rn "CR-126" /app/backend --include=*.py` | Markers in phone.py (2), schemas.py (1), pos.py (5), customers.py (7), scan.py (2), whatsapp.py (1), campaigns.py (4), tests (3) |
| R2 | Unit tests | `cd /app/backend && python -m pytest tests/test_phone_normalize.py -q` | 21 passed |
| R3 | Live checks (fake outlets, self-cleaning) | `python tests/manual/cr126_live_verify.py` and `python tests/manual/cr126_qa_verify.py` | 9/9 and 16/16, cleanup remaining=0 |
| R4 | No DB correction leaked | count `phone_type` exists on restaurant_644 / 541 | 0 / 0 unless real new traffic arrived after deploy |
| R5 | Backend healthy | `curl localhost:8001/api/health`; `tail -n 50 /var/log/supervisor/backend.err.log` | 200, no tracebacks |
| R6 | CR-126 deployed? | Ask the owner / deployer status | If not deployed, **Wave A is blocked** (owner sequence: CR-126 → prod → Wave A) |
| R7 | CR-069 closed by owner smoke | Check `CR_STATUS_DASHBOARD.md` and ask the owner | Must be closed; Wave A touches the same files |
| R8 | 7 CAFE 103 QA test customers | Query restaurant_644 for the test phones/names; confirm 0 visits / 0 orders before any delete | Owner approval needed before deleting (shared DB) |
| R9 | Duplicate created for `01772654157`? | Query restaurant_644 for phone `1772654157` | If one now exists, record it for Wave C merge (accepted risk G1) |
| R10 | Plan drift for Wave A | Re-read Wave A plans (CR-113, CR-114, CR-115, CR-110 amend, BUG-028) against current code. CR-114 snapshot should add a `landline_count` metric (see the IA §7 conflict check) | Note any line drift caused by CR-126 edits in `schemas.py`, `pos.py`, `customers.py` |

### Known open risks to restate to the owner (accepted, not bugs)
- G1: duplicate for the CAFE 103 `01772654157` customer until Wave C.
- G3: foreign mobiles without cc are labelled "landline" (Palm House).
- G4: untagged old landlines still get WhatsApp attempts.
- G6: direct-send (pos.py ~3373), POS webhook send (~3521), manual send (whatsapp.py ~1634) and resend (~2344) are not landline-gated.
- G7: "WhatsApp reachable" counts in analytics.py:213 include landlines.

### Wave C must include (carry forward)
- CR-085-B: backfill `phone_type` across all tenants using `classify_phone_type`. Canonicalize `01772654157` and merge any duplicate. Flag placeholders and foreign-without-cc for CR-116 review.
- Fix the UK 07… strip and the `+9754` misparse.

---

## 4. Key docs
- PRD: `/app/memory/PRD.md`
- Dashboard: `/app/memory/CR_STATUS_DASHBOARD.md` (CR-126 = ✅ QA PASS)
- Decisions: `/app/memory/DECISIONS_LOG.md`
- CR-126: `discovery/…INTAKE.md`, `planning/…IMPLEMENTATION_PLAN.md`, `planning/CR_126_PLAN_RECHECK_ADDENDUM.md`, `qa/CR_126_QA_HANDOVER.md`, `qa/CR_126_QA_REPORT.md`
- DQ-1: `investigations/INV_025_DQ1_BATCH_REINVESTIGATION_POST_CR124_CR479.md`

---

## 5. Recheck results (2026-11-02, later session)
- R1 PASS · R2 PASS 21/21 · R3 PASS 9/9 + 16/16 (fake outlets, real counts unchanged) · R4 PASS 0/0 · R5 PASS · R9 PASS (no new duplicate; the 2nd match is the QA customer 'Fir Hills' +1).
- R6 OPEN (CR-126 not deployed) · R7 OPEN (CR-069 owner smoke) · R8 CLOSED — owner: KEEP the 7 QA test customers (no deletion; see DECISIONS_LOG 2026-11-02 [R8]).
- R10 DONE: `planning/WAVE_A_R10_PLAN_DRIFT_RECHECK_2026_11_02.md`. G1 mostly delivered by CR-124, G2 scope drift, G3 line drift only, G4 BLOCKED (script missing).
- New: CR-127 registered and ruled (Unknown name recovery; forward fix joins G2).
