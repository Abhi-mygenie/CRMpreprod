# CR-126 — QA Handover: Indian Landline Phone Support

**Role**: Implementation · **Plan**: `planning/CR_126_IMPACT_ANALYSIS_AND_IMPLEMENTATION_PLAN.md` + `planning/CR_126_PLAN_RECHECK_ADDENDUM.md` · **Risk**: LOW · **No DB correction / no backfill.**

## Edits (all marked `CR-126`)
| Edit | File | Change |
|---|---|---|
| E1 | `core/phone.py` | India validation accepts first digit 1-9 (was 6-9); new `classify_phone_type(digits, cc)` returns `landline` (cc +91, 10 digits, first 1-5, not all same) or `mobile` |
| E2 | `models/schemas.py` | `Customer.phone_type: Optional[str] = None` |
| E3 | `routers/pos.py` | Import + W1 order auto-create, W2 payment webhook create, W3 POS create, W4 POS update |
| E4 | `routers/customers.py` | Import + W8 sync create, W9 CRM create, W10 CRM update, W11 CSV classifier + import payload, W12 QR registration |
| E5 | `routers/scan.py` | Import + W13 skip-otp create |
| E6 | `core/whatsapp.py` | `trigger_whatsapp_event` returns None for `phone_type == "landline"` (plan name fix G5) |
| E7 | `routers/campaigns.py` | Audience excludes landlines (send + target count); run doc `landline_excluded` |
| E8 | `tests/test_phone_normalize.py` | 7 landline/regression cases + `test_classify_phone_type`; `1234567890` now `ok` |

## Self-test
- `pytest tests/test_phone_normalize.py` → **21/21 PASS** (V1–V10, V17, V18, V19).
- `tests/manual/cr126_live_verify.py` (fake outlet `cr126_test_outlet`, preprod DB, auto-cleanup) → **9/9 PASS**:
  - V11: POS create `01772654157` gives `1772654157`, `phone_type=landline`, `phone_raw` kept. Mobile is tagged `mobile`.
  - V12: POS order auto-create with `01124567890` gives a new landline customer.
  - V13/V14: CRM create gives landline/mobile.
  - V9: `1111111111` is still rejected (422).
  - V15: landline is skipped before send; mobile and legacy (no `phone_type`) pass the gate.
  - Cleanup: 5 test customers deleted, 0 remaining, no transactions or logs written.
- Ruff F-checks: 12 findings, **all already present before this change** (same count on stashed HEAD). 0 new.
- Backend reload is healthy (`/api/health` 200).
- V16 (campaign counts) was checked by code review only. Not run live, so no campaign was created on the shared DB.

## Accepted risks (owner, addendum §5–6)
- CAFE 103 `01772654157` (218 visits) is stored with a leading 0. The next POS order with that number creates a duplicate until DQ-1 Wave C.
- Old untagged landlines still get WhatsApp attempts until Wave C tags them.
- Placeholder numbers (1000000001, 3265…) are now accepted as landline and linked to their existing customer.
- Direct-send, manual send and resend are not gated. Reachable counts and UI are unchanged.

## QA checklist
1. Re-run both test files.
2. On a test outlet: create a POS order with a landline and confirm the customer has `phone_type: "landline"`.
3. Fire a points event for that customer: no WhatsApp log row and a "skipping landline" info log.
4. Run a campaign on an audience with 1 landline: `landline_excluded: 1` and target count reduced.
5. Regression: Indian mobile, +44/+61 and invalid 9-digit numbers behave exactly as before.
