# CR-126 — QA Report: Indian Landline Phone Support

**Role**: QA · **Date**: 2026-11-02 · **Input**: `qa/CR_126_QA_HANDOVER.md` · **No code changed by QA.**

```
QA complete: CR-126
Result: PASS
Tests: 46 total, 46 pass, 0 fail
Failures: none
Coverage: 8/8 files, 9/9 write paths, WhatsApp gate, campaign send + resend count
Registry: SYNCED
Report: qa/CR_126_QA_REPORT.md
Next: Owner smoke → production deploy → DQ-1 Wave A
```

## 1. Test suites
| Suite | Result |
|---|---|
| `pytest tests/test_phone_normalize.py` (unit: normalize + classify + phone_match) | 21/21 PASS |
| `tests/manual/cr126_live_verify.py` (implementation self-test, re-run by QA) | 9/9 PASS |
| `tests/manual/cr126_qa_verify.py` (new QA ad-hoc tests) | 16/16 PASS |

All live tests ran on fake outlets (`cr126_test_outlet`, `cr126_qa_outlet`) against the preprod DB. Cleanup was verified: 0 records left in customers, campaigns, campaign_runs, whatsapp_message_logs and points_transactions.

## 2. Checklist results
| # | Handover item | Result | Evidence |
|---|---|---|---|
| 1 | Re-run both test files | PASS | 21/21, 9/9 |
| 2 | POS order with landline gives `phone_type: landline` | PASS | V12 `01124567890` → `1124567890` landline; QA-5 the same landline links back (no duplicate) |
| 3 | Points event for landline: no send | PASS | V15 returns None and the sender is never called; mobile and legacy (no `phone_type`) still pass |
| 4 | Campaign with 1 landline | PASS | QA-10 run doc `audience 4 / opted_out 1 / landline_excluded 1 / target 2`; QA-10b landline missing from the bulk send, mobile + legacy sent |
| 5 | Regression: mobile, +44/+61, invalid | PASS | unit cases; QA-7 +44 stays mobile; QA-3/QA-2 invalid still flagged `phone_invalid`; V9/QA-6b all-same rejected (422) |

## 3. Ad-hoc coverage added by QA
| Test | Path | Result |
|---|---|---|
| QA-1a/b | POS update W4: mobile → landline → mobile re-tags `phone_type` | PASS |
| QA-4/4b | POS lookup W5 finds a landline with or without the leading 0 | PASS |
| QA-5b | Placeholder `1000000001` is created, then linked on the 2nd order (owner decision) | PASS |
| QA-5c | Blank phone is still a guest order | PASS |
| QA-6 | CRM update W10 → landline | PASS |
| QA-8 | CSV classifier W11: landline / mobile / invalid | PASS |
| QA-9 | QR skip-otp W13 → landline | PASS |

## 4. Production-data spot check (read-only)
- CAFE 103 and Palm House: `phone_type` is set on 0 of 346 and 0 of 313 customers. This confirms **no DB correction**.
- `1772804848` (Oberoi Cecil) now matches its existing record.
- `9816688804` (mobile) matches as before.

## 5. Notes (no failures)
| Severity | Note |
|---|---|
| NOTE | Accepted risk G1 confirmed: `01772654157` on CAFE 103 does **not** match the stored record (stored with a leading 0). The next POS order will create a duplicate until DQ-1 Wave C. |
| NOTE | Old untagged landlines (e.g. Oberoi Cecil) still pass the WhatsApp gate until Wave C (owner decision). |
| NOTE | Sync W8 is covered by code review only (needs the MyGenie POS API). The edit is the same one-line pattern as W3. |
| NOTE | Error text on human paths is still "Enter a valid mobile number". It is shown only for invalid numbers, not landlines. |
| NOTE | Ruff: 12 F-findings, all present before this change. 0 new. |
