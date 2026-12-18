# INV-025 — DQ-1 Batch Re-Investigation Post CR-124 (International Phone) + CR-479 (POS International Phone UI)

**Date**: 2026-11-02
**Role**: Investigation Agent
**Trigger**: Owner asked — "CR-479 means international numbers are now considered. Does the DQ-1 batch need any changes?"
**Method**: Code-reality inspection of `/app/backend/` (preprod `main` branch, fresh clone 2026-11-02) cross-referenced against all DQ-1 planning docs, CR-124 IA/Impl plan, BUG-044/045, and CR-085 IA.
**No code changed. No data written.**

---

## 0. Executive Summary

CR-124 (international phone support) and BUG-044/045 (POS search/lookup gaps) have **already shipped** in this codebase. CR-479 (POS frontend international phone UI) is POS-side — CRM is already ready to receive international phones.

Of the **17 DQ-1 items** (CR-111→117, BUG-035→040, carry-overs 085-B/087/101/PROC-001):

| Verdict | Count | Items |
|---|---|---|
| ✅ **SUPERSEDED** (no work needed) | 2 | CR-111, BUG-036 |
| 🟡 **MINOR AMENDMENT** (plan text only, no scope change) | 4 | CR-113, CR-114, CR-116, CR-117 |
| 🟢 **NO CHANGE** (plan valid as-is) | 9 | CR-112, CR-115, BUG-035, BUG-037, BUG-038, BUG-039, BUG-040, CR-087, CR-101 |
| 🔴 **NEW FINDING** (action item from CR-124) | 2 | 085-B amendment (un-flag 14 international customers) + BUG-038 still live |

**Bottom line: the DQ-1 batch structure, wave sequence, and execution order remain valid. Two items are already done (CR-111/BUG-036). Four need minor doc amendments. No scope expansion. No new CRs.**

---

## 1. What CR-124 + BUG-044/045 Changed (Code Reality)

### 1.1 `core/phone.py` — The single normalizer (CHANGED by CR-124)

| Aspect | Before CR-124 | After CR-124 |
|---|---|---|
| Non-India prefix detection | `_CC_RE.match()` regex only, India `+91` fell through | Known-prefix lookup (`_KNOWN_CC` 22 entries, CR-125 extended), longest-match first, regex fallback |
| Explicit non-India `cc_in` | Ignored — India strip path ran anyway | `cc_in != INDIA_CC` → skip India strip entirely |
| E.164 raw input (`+447911123456`) | Detected `+44` via regex | Detected via `_KNOWN_CC` lookup (faster, deterministic) |
| India validation | `len==10 and digits[0] in "6789" and len(set)>1` | **Unchanged** — only for `cc == "+91"` |
| Non-India validation | `6 <= len <= 15` | **Unchanged** |
| `phone_match()` | `+91` tolerant (`$in ["+91", null, ""]`), non-+91 exact | **Unchanged** |

**Impact on DQ-1**: Every DQ-1 item that calls `normalize_phone()` or `phone_match()` now inherits correct international behavior. No DQ-1 plan assumed India-only normalization — all were designed around the `(phone, country_code, status)` tuple.

### 1.2 `routers/customers.py` — CSV importer (CHANGED by CR-124)

| Aspect | Before CR-124 | After CR-124 |
|---|---|---|
| `_validate_and_classify_row()` | Own 10-digit validator, no `normalize_phone` | Uses `normalize_phone(phone, row_cc)`, rejects `status=="invalid"` |
| `country_code` column | Ignored; `+91` hardcoded | Optional column parsed, defaults `+91` when absent |
| Dedup key | Raw `phone` string | `f"{clean_cc}:{clean_phone}"` — cc-aware |
| Import storage | `country_code: "+91"` hardcoded | `country_code: clean_cc` from normalize result |
| Sample template | 7 columns (no cc) | 9 columns including `country_code` + international example row |

**Impact on DQ-1**: **CR-111 is fully superseded.** The CR-124 IA itself stated "CR-111 scope folded into CR-124." Code confirms it.

### 1.3 `routers/pos.py` — Trigger event fallback (CHANGED by CR-124)

Line 2591: `"country_code": _cc` (was hardcoded `"+91"`) — uses cc from `normalize_phone`. **BUG-044** (search projection) and **BUG-045** (lookup schema+call+response) both shipped.

### 1.4 What is NOT in the codebase (DQ-1 items still pending)

| Item | Evidence of absence |
|---|---|
| `link_status` field on orders | `grep -rn "link_status" /app/backend/` → 0 hits |
| `pos_guest_events` collection | `grep -rn "pos_guest_events" /app/backend/` → 0 hits |
| `mygenie_token_invalid` flag | `grep -rn "mygenie_token_invalid" /app/backend/` → 0 hits |
| `phone_invalid` / `phone_raw` on `Customer` schema | `grep -n "phone_invalid\|phone_raw" models/schemas.py` → 0 hits |
| `data_quality_daily` / snapshot script | `ls core/data_quality.py` → NOT FOUND |
| `scripts/cleanup/` directory | `ls scripts/cleanup/` → NOT FOUND |
| BUG-038 fix (`phone_match` → `phone_match_doc`) | `customers.py:471` still reads `phone_match.get("pos_customer_id")` — **function, not document** |
| Resume/re-link in sync loops | No `resume` param on sync endpoints |

---

## 2. Per-Item Verdict

### ✅ SUPERSEDED — No Work Needed

#### CR-111 (Importer phone validation via `normalize_phone`) + BUG-036

**Verdict**: **FULLY SUPERSEDED by CR-124.**

CR-124 rewrote `_validate_and_classify_row()` to call `normalize_phone(phone, row_cc)` (line 114), added `country_code` column support (line 113), cc-aware dedup key (line 118), and derived cc in import storage (line 137). Every gap identified in the CR-111 IA is closed:

| CR-111 Gap | Status |
|---|---|
| G-1: junk phone `0000000000` accepted | ✅ Fixed — `normalize_phone` returns `invalid` (India digit[0] check) |
| Importer doesn't call `normalize_phone` | ✅ Fixed — line 114 |
| `country_code: "+91"` hardcoded | ✅ Fixed — line 137 uses `clean_cc` |
| Q1 (honour cc column?) | ✅ Answered — CR-124 Q6=a, cc column added |
| Update key: raw phone string | ✅ Fixed — line 1655 uses `phone_match()` |

**Action**: Remove CR-111 and BUG-036 from DQ-1 active queue. Mark as `🟢 CLOSED — superseded by CR-124`.

---

### 🟢 NO CHANGE — Plan Valid As-Is

#### CR-112 (Unique partial index `(user_id, phone, country_code)`)

The planned compound index `{user_id: 1, phone: 1, country_code: 1}` with `partialFilterExpression: {phone: {$type: "string", $ne: ""}, phone_invalid: {$ne: true}}` is **still correct and more important than before**. International phones mean `(user_id, "7911123456", "+44")` and `(user_id, "7911123456", "+91")` are **different customers** — the index correctly distinguishes them.

**Still depends on**: Wave C complete (dup groups = 0).
**No amendment needed.**

#### CR-115 (Sync resilience: 401 flag, resume, re-link)

- **(a) 401 flag + banner**: Unrelated to phone format. No change.
- **(b) Resume**: Unrelated. No change.
- **(c) Ordering guard**: Unrelated. No change.
- **(d) Re-link**: Owner ruled Q4 = `pos_customer_id` only (no phone fallback). International phones don't affect pid matching. The underlying `normalize_phone(cust_mobile)` at `migration.py:219` now correctly handles international `cust_mobile` via CR-124 — but this is the EXISTING order_sync lookup path, not the re-link path. Re-link uses pid-only.

**No amendment needed.**

#### BUG-035 (Token script wrong selector)

Checks `mygenie_token.startswith("dp_live_")` — phone-unrelated. **No change.**

#### BUG-037 (Orders never re-linked when customer arrives)

Structural issue: `customer_sync` inserts customer but never looks back at `orders`. Phone format doesn't affect the gap. The fix (CR-115-B) uses pid-only re-link. **No change.**

#### BUG-038 (`phone_match` function vs `phone_match_doc` document)

**STILL LIVE in code** — `customers.py:471` reads `phone_match.get("pos_customer_id")` (the imported function) instead of `phone_match_doc.get(...)` (the found document at line 462). Line 474 assigns `existing = phone_match` (function) instead of `phone_match_doc`.

This bug is **unrelated to CR-124** — it's a variable-name confusion, not a phone-format issue. The plan to fix it inside CR-113(b) remains correct.

**⚠️ Note**: With CR-124, international customers are more likely to hit the F11 dedup path (a `+44` number coming through POS create followed by sync could match the same phone). The bug is therefore slightly **more impactful** now — every F11 dedup hit silently fails, and the existing customer's `pos_customer_id` is never updated. **Priority unchanged (P2) but real-world frequency may increase.**

#### BUG-039 (Placeholder `pos_customer_id` 0 / INT64_MAX)

Unrelated to phone format. **No change.**

#### BUG-040 (Script hardcodes password)

Unrelated to phone. **No change.**

#### CR-087 (Backfill orphaned orders + merge duplicates)

The backfill uses `pos_customer_id` matching (O-A) and duplicate-group merge (085-B). The pid-based re-link is phone-agnostic. The merge logic operates on groups identified by `(phone, country_code)` — this key is **already cc-aware** in the plan. **No change.**

#### CR-101 (Data hygiene: password_hash, orphans, otps, coupon spaces)

All items are phone-unrelated. **No change.**

---

### 🟡 MINOR AMENDMENT — Plan Text Updates Only

#### CR-113 (DQ logging & visibility)

| Sub-item | Amendment needed? | Detail |
|---|---|---|
| (a) `order_sync` link_status | **MINOR** | Classification logic uses `normalize_phone(cust_mobile)` → `status`. With CR-124, a valid `+44` phone returns `status="ok"` not `"invalid"`. This is **correct behavior** — the classification `unlinked_invalid_phone` now only fires for genuinely invalid phones (not international ones). **The IA's classification table is still correct.** Only doc note: "CR-124 ensures international phones are classified as `unlinked_no_customer` (valid phone, no matching customer) rather than `unlinked_invalid_phone`." |
| (b) `customer_sync` counters | **NONE** | BUG-038 fix scope unchanged. `flagged_phone_count` counts `phone_invalid:true` — now correctly excludes valid international phones (CR-124 normalizer). |
| (c) W2 guest trace | **NONE** | Guest branch logic unchanged by CR-124. |
| (d) `phone_invalid` filter + badge | **MINOR** | The `phone_invalid:true` population is now SMALLER (valid international phones are no longer falsely flagged on new writes). The filter/badge is MORE useful (higher signal-to-noise). Add doc note: "Post CR-124, `phone_invalid` population is genuinely invalid phones only. Legacy international phones flagged before CR-124 will be un-flagged by 085-B." |
| (e) prod request-log | **NONE** | Unrelated. |
| BUG-039 classification | **NONE** | Unrelated to phone format. |

**Action**: Update IA §2.1 with one-line notes about CR-124 classification behavior. No scope change, no new code.

#### CR-114 (DQ snapshot script)

| Metric | Amendment? | Detail |
|---|---|---|
| `dup_groups` | **MINOR** | Original grouped `country_code∈{+91,null,""}→"+91"`. Must add: "For non-+91 cc values, group by exact cc." This was **already implicit** in the design ("+91 normalization" only applies to India), but should be explicit now that international data exists. |
| `invalid_unflagged` | **NONE** | Uses `normalize_phone` rule — CR-124 already corrected. International phones that pass validation won't be flagged. |
| `null_cc` | **NONE** | Still counts legacy null-cc docs. |
| `orphan_orders` | **NONE** | Phone-agnostic (uses `customer_id:null AND pos_customer_id/cust_mobile`). |
| Others | **NONE** | — |

**Action**: Clarify `dup_groups` grouping rule for non-+91 cc. One-line change in plan §2.2.

#### CR-116 (Discrepancy report generator)

| Category | Amendment? | Detail |
|---|---|---|
| J (junk phone) | **MINOR** | Must re-run `normalize_phone` with CR-124 rules on all `phone_invalid:true` docs. Some previously "unfixable" phones (the 14 international ones) are now VALID. These move from category J to a **new** category: "I — valid international, incorrectly flagged (un-flag in 085-B)". |
| F (fixable by normalizer) | **NONE** | 53 fixable phones are India-format variants — unchanged. |
| D (duplicates / twins) | **MINOR** | Twin detection must use cc-aware grouping. Was already planned, but now explicitly needed because a `+44 7911123456` and a `+91 7911123456` are NOT twins (different cc). |
| Others | **NONE** | — |

**Action**: Add category "I" for incorrectly-flagged international phones. Confirm cc-aware twin detection. Two-line additions to plan.

#### CR-117 (Cleanup runner)

| Action | Amendment? | Detail |
|---|---|---|
| A1-A6 (existing actions) | **NONE** | pid merge, phone merge, blank-phone, hygiene — all unchanged. |
| **NEW A7** | **ADD** | "Re-validate `phone_invalid:true` customers against CR-124 `normalize_phone` rules. If now valid (e.g., international phones that were flagged by pre-CR-124 India-only validation), unset `phone_invalid`, update `phone`/`country_code` to normalized values, record in `data_cleanup_audit`." |

**Impact**: The 14 genuine international customers identified in CR-085 probe (r541 mostly, cc= `+61`, `+44`, `+34`, `+33`, `+49`, `+975`) were flagged `phone_invalid:true` because the pre-CR-124 normalizer applied India validation to all phones. These are now valid under CR-124's non-India `6-15 digit` rule. 085-B must un-flag them.

**Action**: Add A7 to CR-117 plan; add to 085-B scope. ~5 lines of logic in the cleanup runner.

---

### 🔴 NEW FINDINGS

#### Finding 1: 085-B scope amendment — un-flag international customers

**14 customers** (confirmed in CR-085 IA §2 probe) have `phone_invalid:true` because they were written before CR-124. Their phones are valid international numbers. After 085-B cleanup, they should be:
- `phone_invalid` unset (or `false`)
- `phone` = their national digits (already correct from CR-085-A normalization)
- `country_code` = their actual cc (may need re-derivation from `phone_raw` if stored)

**This is NOT a new CR** — it fits naturally into 085-B's existing "re-parse" step (CR-117 Q6: "F re-parse of unambiguous foreign cc as system action"). The owner already approved this concept. The amendment is: the re-parse now uses CR-124's normalizer, which correctly identifies these 14 as valid.

**Estimated extra work**: 0 — the re-parse step was already planned; it just produces more "valid" results now.

#### Finding 2: BUG-038 still live — increased real-world impact

`customers.py:471` still references `phone_match` (the function) instead of `phone_match_doc` (the document). With POS now sending international phones (CR-479), the F11 dedup path in `customer_sync` is more likely to be hit (same phone created via POS create with `+44` cc, then sent again in sync). Every hit silently fails (AttributeError caught by try/except), and the existing customer's `pos_customer_id` is **not updated**.

**Not a new bug** — registered as BUG-038. But **real-world frequency increases** post CR-479. Priority remains P2 (fix is 2 lines, planned inside CR-113(b)).

---

## 3. Wave Sequence Impact

```
ORIGINAL:
Wave A: CR-111 → CR-113 (+BUG-028) → CR-114 → CR-115 → CR-110 amend → QA → deploy → baseline
Wave B: CR-116 → reports → approvals
Wave C: CR-117 → CR-085-B → CR-087 → CR-101, each + PROC-001
Wave D: CR-112 → CR-086 → 7-day DQ watch → Closure

POST CR-124:
Wave A: ~~CR-111~~ → CR-113 (+BUG-028,+BUG-038) → CR-114 → CR-115 → CR-110 amend → QA → deploy → baseline
         ^^^^^^^^^
         REMOVED (superseded)
Wave B: CR-116 (minor: +category I for un-flag intl) → reports → approvals
Wave C: CR-117 (+A7 un-flag intl) → CR-085-B (+un-flag 14 intl) → CR-087 → CR-101, each + PROC-001
Wave D: CR-112 → CR-086 → 7-day DQ watch → Closure
```

**Net change**: Wave A loses 1 item (CR-111). Wave C gains ~5 lines (A7). Everything else is doc amendments.

---

## 4. Open Questions (for owner)

**None new.** All original DQ-1 owner questions (Q1–Q10) remain valid as answered. The only delta is:

| Item | Original Q | CR-124 Impact |
|---|---|---|
| CR-117 Q6 | "F re-parse as system action when cc unambiguous?" | Still applies — answer broadens from "53 fixable" to "53 fixable + 14 international un-flag" |
| CR-111 Q1 | "Honour country_code column?" | **Moot** — CR-124 already shipped it |

---

## 5. Cross-Reference: What POS CR-479 Means for CRM

CR-479 is POS frontend work — international phone input UI on the POS app. CRM's role is to **receive and store** these phones correctly. Status:

| CRM Surface | Ready? | Evidence |
|---|---|---|
| `POST /pos/customers` (create) | ✅ | `normalize_phone` with cc detection (CR-124) |
| `PUT /pos/customers/{id}` (update) | ✅ | Same normalizer |
| `POST /pos/customer-lookup` | ✅ | BUG-045 shipped — accepts `country_code` param |
| `GET /pos/customers?search=` | ✅ | BUG-044 shipped — returns `country_code` in projection |
| `POST /pos/orders` (webhook) | ✅ | `normalize_phone(cust_mobile)` detects embedded cc |
| `POST /pos/webhook/payment-received` | ✅ | Same normalizer |
| `POST /pos/trigger-event` | ✅ | CR-124 fixed hardcoded `"+91"` → uses `_cc` |
| WhatsApp send | ✅ | Reads stored `country_code` from customer doc |
| CSV import | ✅ | CR-124 added `country_code` column support |
| Scan & Order | ✅ | CR-124 inherited via phone.py |

**CRM is fully ready for CR-479 international phones. No further work needed on the CRM side.**

---

```
Investigation complete: INV-025
Scope: DQ-1 batch (17 items) re-examined against CR-124/BUG-044/045/CR-479
Findings: 2 superseded (CR-111, BUG-036) · 4 minor amendments (CR-113/114/116/117) · 9 unchanged · 2 new findings (085-B un-flag + BUG-038 increased impact)
Wave sequence: valid, minus CR-111 from Wave A
Owner questions: none new
Code changed: NONE
Data written: NONE
Next: owner acknowledges → Planning amendments (5 min each) → proceed with Wave A (starting CR-113)
```
