# CR-126 — Impact Analysis + Implementation Plan: Indian Landline Phone Number Support

**Date**: 2026-11-02 · **Role**: Planning Agent · **Intake**: `discovery/CR_126_INDIAN_LANDLINE_PHONE_SUPPORT_INTAKE.md` · **Status**: IA + Impl Plan combined · **No code changed.**

---

## 0. Planning Session Start

```
Project: MyGenie CRM
Role selected: PLANNING
Reason: CR-126 registered, all owner decisions locked (Q1-Q3). Needs IA + Implementation Plan.
Risk level: LOW
Docs read: Intake doc, core/phone.py, 17 normalize_phone call sites, whatsapp.py send path, campaigns.py audience filter, schemas.py Customer, test_phone_normalize.py
Blocked by unknowns: none
Next action: Write IA + Impl Plan → owner approval → Implementation
```

---

## 1. Code Reality

### 1.1 `core/phone.py` — The normalizer (76 LOC)

**Current India validation (line 58-59):**
```python
if cc == INDIA_CC:
    valid = len(digits) == 10 and digits[0] in "6789" and len(set(digits)) > 1
```

This is the ONLY gate. Mobile numbers pass (`digits[0] in "6789"`). Everything else — including valid Indian landlines — is `invalid`.

**Current India strip logic (lines 51-55):**
```python
digits = re.sub(r"\D", "", raw_s)
if len(digits) == 12 and digits.startswith("91"):
    digits = digits[2:]              # +91 prefix strip
elif len(digits) == 11 and digits.startswith("0"):
    digits = digits[1:]              # Trunk prefix strip ← landline 01772654157 → 1772654157
```

The leading-0 strip already works for landlines. Input `01772654157` → `1772654157` (10 digits). Then fails the mobile check because `digits[0] = "1"`.

**Return signature**: `Tuple[str, str, str]` — `(digits, cc, status)`. **17 call sites** unpack this 3-tuple. Changing to 4-tuple would require editing all 17 — HIGH risk. Must preserve 3-tuple.

**`phone_match()`** (line 68-75): Unchanged — landlines match by `(user_id, phone, cc)` same as mobile. +91 tolerance `$in ["+91", None, ""]` applies to landlines too.

### 1.2 Normalizer call sites (17 total, 5 files)

| # | File:line | Path | Unpacks as | Stores phone_type? |
|---|---|---|---|---|
| W1 | `pos.py:698` | POS order `_find_or_create_customer` | `_ph, _cc, _pst` | Needs adding |
| W2 | `pos.py:1850` | POS payment webhook | `_ph, _cc, _pst` | Needs adding |
| W3 | `pos.py:239` | POS customer create | `_ph, _cc, _pst` | Needs adding |
| W4 | `pos.py:420` | POS customer update | `_ph, _cc, _pst` | Needs adding |
| W5 | `pos.py:2165` | POS customer lookup | `_ph, _cc, _pst` | NO (read path) |
| W6 | `pos.py:2927` | POS address lookup | inline | NO (read path) |
| W7 | `pos.py:2576` | POS trigger event | `_ph, _cc, _` | NO (read path) |
| W8 | `customers.py:372` | Customer sync | `_sync_ph, _sync_cc, _sync_pst` | Needs adding |
| W9 | `customers.py:803` | CRM customer create | `_ph, _cc, _pst` | Needs adding |
| W10 | `customers.py:1817` | CRM customer update | `_ph, _cc, _pst` | Needs adding |
| W11 | `customers.py:114` | CSV import classifier | `clean_phone, clean_cc, ph_status` | Needs adding |
| W12 | `customers.py:1928` | QR registration | `_ph, _cc, _pst` | Needs adding |
| W13 | `scan.py:187` | skip-otp | `phone, cc, pstatus` | Needs adding |
| W14 | `scan.py:265` | lookup | `phone, cc, pstatus` | NO (read path) |
| W15 | `migration.py:219` | Order sync customer lookup | `_ph, _cc, _` | NO (read path) |
| — | `scan.py:878` | Feedback | `phone, cc, pstatus` | NO (no customer create on feedback) |

**9 write paths** need `phone_type`. **8 read paths** don't.

### 1.3 WhatsApp send — `core/whatsapp.py:834-840`

```python
phone = customer.get("phone", "").replace(" ", "").replace("-", "")
country_code = (customer.get("country_code") or "+91").replace("+", "")
if not phone:
    logger.warning(f"Customer {customer.get('id')} has no phone number")
    return None
```

No `phone_type` check today. `phone_invalid` is NOT checked here either — it's checked at the caller level (POS lookup, campaign audience filter). CR-126 adds the landline check here (single gatekeeper).

### 1.4 Campaign audience — `routers/campaigns.py:385`

```python
eligible = [c for c in customers if c.get("whatsapp_opt_in") is not False]
```

Filters opted-out only. Does NOT filter `phone_invalid` or `phone_type`. Landline exclusion should be added alongside the opt-out filter.

### 1.5 `Customer` model — `models/schemas.py:447`

`extra="ignore"` — fields not declared are stripped from API responses. `phone_invalid` and `phone_raw` are NOT declared (grep confirmed). CR-126 adds `phone_type: Optional[str] = None`.

### 1.6 Existing tests — `tests/test_phone_normalize.py`

12 parametrized normalize cases + 2 phone_match cases. Landline inputs (`01772654157`, `1772804848`) are NOT tested. Test for `1234567890` expects `invalid` — this WILL CHANGE (now accepted as landline).

**Code reality: NONE** — no landline detection, no `phone_type` field, no `classify_phone_type` helper.

---

## 2. Design

### 2.1 Key decision: preserve 3-tuple return

Adding a 4th return value to `normalize_phone` would require editing all 17 call sites — unacceptable risk. Instead:

1. **Widen the India validation** in `normalize_phone` to accept landline digits (return `status="ok"/"fixed"`, not `"invalid"`)
2. **Add `classify_phone_type(digits, cc) → str`** as a separate helper
3. **Write paths call the helper** and store `phone_type` on customer docs
4. **Read paths unchanged** — they don't need `phone_type`

### 2.2 Indian landline detection rule

After existing 0-prefix stripping (line 54), digits are 10 characters. Detection:

```
10 digits, digits[0] in "6789", len(set) > 1  →  MOBILE     (existing, unchanged)
10 digits, digits[0] in "12345", len(set) > 1  →  LANDLINE   (new)
Everything else                                 →  INVALID    (existing, unchanged)
```

Why `digits[0] in "12345"`: Indian STD codes after 0-strip always start with 1-5 (areas like 11=Delhi, 22=Mumbai, 33=Kolkata, 44=Chennai, 177=Shimla, etc.). `digits[0] in "06789"` are mobile (6-9) or impossible after strip (0). `len(set) > 1` blocks all-same-digit placeholders.

**Trade-off acknowledged**: Some junk numbers like `1234567890` will now be accepted as "landline" instead of rejected. This is acceptable because:
- They already exist in the DB (pre-CR-085 data)
- DQ-1 CR-116 report flags them for manual review
- Better to accept a real hotel front desk than reject it

### 2.3 `phone_type` values

| Value | Meaning | WhatsApp? |
|---|---|---|
| `"mobile"` | Indian mobile or international mobile | ✅ Yes |
| `"landline"` | Indian landline (STD code number) | ❌ No |
| `None` (absent) | Legacy record, assume mobile | ✅ Yes |

---

## 3. Implementation Plan — Edit by Edit

### E1: `core/phone.py` — Widen India validation + add `classify_phone_type` helper

**Line 58-59** — Replace single mobile check with mobile-or-landline:

```python
# CURRENT:
if cc == INDIA_CC:
    valid = len(digits) == 10 and digits[0] in "6789" and len(set(digits)) > 1

# NEW (CR-126):
if cc == INDIA_CC:
    if len(digits) == 10 and digits[0] in "6789" and len(set(digits)) > 1:
        valid = True   # Mobile
    elif len(digits) == 10 and digits[0] in "12345" and len(set(digits)) > 1:
        valid = True   # Landline (STD code after 0-strip)
    else:
        valid = False
```

**After line 75** — Add new helper:

```python
def classify_phone_type(digits: str, cc: str) -> str:
    """CR-126: Returns 'mobile' or 'landline'. Call after normalize_phone on write paths."""
    if cc == "+91" and len(digits) == 10:
        if digits[0] in "6789":
            return "mobile"
        if digits[0] in "12345" and len(set(digits)) > 1:
            return "landline"
    return "mobile"  # Non-India or fallback = mobile
```

**LOC**: ~12 new lines. **Risk**: LOW — additive branch; mobile path unchanged; non-India path unchanged.

### E2: `models/schemas.py` — Add `phone_type` to Customer model

**Line ~470** (after `whatsapp_opt_in`):

```python
phone_type: Optional[str] = None  # CR-126: "mobile" | "landline" | None (=mobile)
```

**LOC**: 1 line. **Risk**: LOW — additive optional field, `extra="ignore"` means existing docs without it serialize as `None`.

### E3: `routers/pos.py` — Store `phone_type` on 4 write paths

Each write path adds one line after the `normalize_phone` call. Import `classify_phone_type` at top.

**Line ~1 (import):**
```python
from core.phone import normalize_phone, phone_match, classify_phone_type  # CR-126: +classify
```

**W1 — `_find_or_create_customer` (line ~733):** Add to customer create dict:
```python
"phone_type": classify_phone_type(_ph, _cc),  # CR-126
```

**W2 — payment webhook (line ~1889):** Same in auto-create dict:
```python
"phone_type": classify_phone_type(_ph, _cc),  # CR-126
```

**W3 — POS customer create (line ~266):** Same in `customer_doc`:
```python
"phone_type": classify_phone_type(_ph, _cc),  # CR-126
```

**W4 — POS customer update (line ~422):** Add after phone normalization:
```python
update_dict["phone_type"] = classify_phone_type(_ph, _cc)  # CR-126
```

**LOC**: 5 lines (1 import + 4 stores). **Risk**: LOW — additive key in existing dicts.

### E4: `routers/customers.py` — Store `phone_type` on 4 write paths

**Line ~20 (import):**
```python
from core.phone import normalize_phone, phone_match, classify_phone_type  # CR-126: +classify
```

**W8 — Customer sync (line ~380):** Add to `customer_data` dict:
```python
"phone_type": classify_phone_type(_sync_ph, _sync_cc),  # CR-126
```

**W9 — CRM create (line ~805):** After normalize, before doc build — pass to customer doc (the doc is built further down; add to the insert dict).

**W10 — CRM update (line ~1820):** After normalize:
```python
update_dict["phone_type"] = classify_phone_type(_ph, _cc)  # CR-126
```

**W11 — CSV import classifier (line ~137):** Add to return dict:
```python
"phone_type": classify_phone_type(clean_phone, clean_cc),  # CR-126
```
And in `import_customers` payload, pass `phone_type` from the classified result.

**W12 — QR registration (line ~1930):** Add to customer doc:
```python
"phone_type": classify_phone_type(_ph, _cc),  # CR-126
```

**LOC**: 6 lines (1 import + 5 stores). **Risk**: LOW — additive.

### E5: `routers/scan.py` — Store `phone_type` on skip-otp create

**Line ~1 (import):**
```python
from core.phone import normalize_phone, phone_match, classify_phone_type  # CR-126: +classify
```

**W13 — skip-otp new customer (line ~210):** Add to `customer_doc`:
```python
"phone_type": classify_phone_type(phone, cc),  # CR-126
```

**LOC**: 2 lines. **Risk**: LOW.

### E6: `core/whatsapp.py` — Skip send for landline customers

**Line ~838** (after phone extraction, before the `if not phone` check):

```python
# CR-126: landline customers cannot receive WhatsApp
if customer.get("phone_type") == "landline":
    logger.info("send_event_message: skipping landline customer %s (%s)", customer.get("id"), phone)
    return None
```

**LOC**: 3 lines. **Risk**: LOW — same pattern as existing `if not phone` skip.

### E7: `routers/campaigns.py` — Exclude landlines from campaign audience

**Line ~385** (after opt-out filter):

```python
# CURRENT:
eligible = [c for c in customers if c.get("whatsapp_opt_in") is not False]
opted_out = len(customers) - len(eligible)

# NEW (CR-126):
eligible = [c for c in customers if c.get("whatsapp_opt_in") is not False and c.get("phone_type") != "landline"]
landline_excluded = sum(1 for c in customers if c.get("phone_type") == "landline")
opted_out = len(customers) - len(eligible) - landline_excluded
```

Same change at **line ~611** (resend path).

Update run doc to include `landline_excluded` count (additive field in the run stats dict).

**LOC**: ~6 lines. **Risk**: LOW — additive filter condition.

### E8: `tests/test_phone_normalize.py` — Add landline test cases

```python
# CR-126: Indian landlines
("01772654157", None, ("1772654157", "+91", "fixed")),   # Shimla landline, 0 stripped
("1772804848", "+91", ("1772804848", "+91", "ok")),      # Shimla landline, no 0
("01124567890", None, ("1124567890", "+91", "fixed")),   # Delhi landline
("02226543210", None, ("2226543210", "+91", "fixed")),   # Mumbai landline
("1111111111", None, ("1111111111", "+91", "invalid")),  # All-same → still invalid
# Existing case update:
("1234567890", None, ("1234567890", "+91", "ok")),       # Was invalid, now accepted (10d, starts 1)
```

Add `classify_phone_type` tests:
```python
def test_classify_phone_type():
    assert classify_phone_type("9876543210", "+91") == "mobile"
    assert classify_phone_type("1772654157", "+91") == "landline"
    assert classify_phone_type("1124567890", "+91") == "landline"
    assert classify_phone_type("7911123456", "+44") == "mobile"
```

**LOC**: ~15 lines. **Risk**: NONE (tests only).

---

## 4. Files WILL Change

| # | File | Edits | Lines | Risk |
|---|---|---|---|---|
| E1 | `core/phone.py` | Widen validation + add `classify_phone_type` | ~12 | LOW |
| E2 | `models/schemas.py` | `phone_type` on Customer | 1 | LOW |
| E3 | `routers/pos.py` | Import + 4 write paths store `phone_type` | 5 | LOW |
| E4 | `routers/customers.py` | Import + 5 write paths store `phone_type` | 6 | LOW |
| E5 | `routers/scan.py` | Import + skip-otp stores `phone_type` | 2 | LOW |
| E6 | `core/whatsapp.py` | Skip send for landlines | 3 | LOW |
| E7 | `routers/campaigns.py` | Exclude landlines from audience + count | 6 | LOW |
| E8 | `tests/test_phone_normalize.py` | Landline test cases + classify tests | 15 | NONE |
| **Total** | **8 files** | | **~50 lines** | **LOW** |

## 5. Files WILL NOT Change

| File | Reason |
|---|---|
| `core/phone.py::phone_match()` | Landlines match by (user_id, phone, cc) same as mobile — no change |
| `core/loyalty.py` | Points earn/redeem — phone type irrelevant |
| `core/coupon.py` | Coupon logic — phone type irrelevant |
| `core/campaign_jobs.py` | Scheduler tick — delegates to campaigns.py |
| `core/loyalty_jobs.py` | Daily cron — filters `phone_invalid` (already correct for landlines) |
| `routers/auth.py` | Login/profile — no phone normalization |
| `routers/whatsapp.py` | Message logs/templates — no customer phone writes |
| `routers/migration.py` | Order sync lookup — read path, no phone_type needed |
| `routers/analytics.py` | Aggregations — phone type irrelevant |
| `services/invoice_generator.py` | Invoice rendering — phone type irrelevant |
| All frontend files | Zero UI change — STD code is part of phone number, not country code dropdown |
| `lib/constants.js` | No change — COUNTRY_CODES stays as-is |
| `core/helpers.py` | Audience query builder — reads from stored docs |

---

## 6. Verification Matrix

| # | Test | Input | Expected | Method |
|---|---|---|---|---|
| V1 | Shimla landline with leading 0 | `normalize_phone("01772654157", "+91")` | `("1772654157", "+91", "fixed")` | pytest |
| V2 | Shimla landline without leading 0 | `normalize_phone("1772804848", "+91")` | `("1772804848", "+91", "ok")` | pytest |
| V3 | Delhi landline | `normalize_phone("01124567890", "+91")` | `("1124567890", "+91", "fixed")` | pytest |
| V4 | Mumbai landline | `normalize_phone("02226543210", "+91")` | `("2226543210", "+91", "fixed")` | pytest |
| V5 | classify mobile | `classify_phone_type("9876543210", "+91")` | `"mobile"` | pytest |
| V6 | classify landline | `classify_phone_type("1772654157", "+91")` | `"landline"` | pytest |
| V7 | classify international | `classify_phone_type("7911123456", "+44")` | `"mobile"` | pytest |
| V8 | Indian mobile UNCHANGED | `normalize_phone("9876543210", "+91")` | `("9876543210", "+91", "ok")` — **zero regression** | pytest |
| V9 | All-same-digit still invalid | `normalize_phone("1111111111", "+91")` | `status="invalid"` | pytest |
| V10 | Junk `0000000000` still invalid | `normalize_phone("0000000000", "+91")` | `status="invalid"` (`0` stripped → `000000000` 9 digits → invalid) | pytest |
| V11 | POS create with landline → customer stored with `phone_type: "landline"` | curl POST /pos/customers | DB check | curl + DB |
| V12 | POS order with landline `cust_mobile` → customer created with `phone_type: "landline"` | curl POST /pos/orders | DB check | curl + DB |
| V13 | CRM create with landline → accepted, `phone_type: "landline"` | curl POST /customers | 200 + DB | curl |
| V14 | CRM create with mobile → `phone_type: "mobile"` | curl POST /customers | 200 + DB | curl |
| V15 | WhatsApp send_event_message for landline customer → skipped, returns None | Log check | `"skipping landline"` in log | log |
| V16 | Campaign audience with 1 landline + 1 opted-out → both excluded, counts correct | curl POST /campaigns/{id}/send | `landline_excluded: 1` | curl |
| V17 | CR-085 regression: `phone_invalid` flag still set for genuinely invalid phones (e.g., 9-digit `985750000`) | pytest | `status="invalid"` | pytest |
| V18 | CR-124 regression: international phone `+44 7911123456` still works | pytest | `("7911123456", "+44", "fixed")` | pytest |
| V19 | CR-100 regression: legacy null-cc customer still found | pytest | `$in` match | pytest |

---

## 7. Conflict Check

| With | Overlap | Resolution |
|---|---|---|
| DQ-1 CR-113 | CR-113 adds `phone_invalid` filter on CustomersPage; CR-126 adds `phone_type` on Customer schema. Same file `schemas.py`. | No overlapping hunks — different fields. CR-126 ships first; CR-113 rebases. |
| DQ-1 CR-114 | Snapshot metrics should distinguish mobile vs landline. | CR-114 plan gains one metric: `landline_count`. No code conflict. |
| DQ-1 CR-085-B | Backfill re-runs normalizer → needs CR-126's landline detection. | CR-126 ships first (owner ruling Q2). 085-B uses `classify_phone_type` on re-parsed results. |
| CR-069 | Different files entirely (whatsapp templates). | None. |
| BUG-038 | Fixed this session (customers.py:471,474). | No conflict — different code region. |

---

## 8. Risk Assessment

| Factor | Rating | Reason |
|---|---|---|
| **Overall** | **LOW** | Additive validation branch + new helper + additive field on write paths |
| Mobile phone regression | NONE | `digits[0] in "6789"` check unchanged — evaluated FIRST |
| International phone regression | NONE | Non-India path unchanged — triggered before India path |
| Existing data | NONE | No data write — CR-126 is forward-only (085-B does backfill) |
| WhatsApp delivery | LOW | Landlines correctly excluded; mobile/international unchanged |
| Identity matching | NONE | `phone_match()` unchanged |
| Hotspot files | `pos.py` (additive key only), `schemas.py` (1 optional field) | Both LOW — no logic change |

---

## 9. Owner Decisions

All locked at Intake (2026-11-02). No new decisions needed.

| # | Decision | Status |
|---|---|---|
| Q1 | Accept landlines, tag, exclude from WhatsApp | ✅ LOCKED (a) |
| Q2 | Standalone CR before DQ-1 | ✅ LOCKED |
| Q3 | Backfill in 085-B, not CR-126 | ✅ LOCKED |

---

## 10. Effort Estimate

| Phase | Scope | Hours |
|---|---|---|
| E1 | `core/phone.py` — validation + helper | 0.5h |
| E2 | `models/schemas.py` | 5 min |
| E3-E5 | Write paths (pos.py + customers.py + scan.py) | 1h |
| E6-E7 | WhatsApp skip + campaign exclude | 0.5h |
| E8 | Tests | 0.5h |
| V1-V19 | Verification | 1.5h |
| **Total** | | **~4h** |

---

```
Planning complete: CR-126
Stage: Impact Analysis + Implementation Plan (combined)
Code reality: NONE (no landline detection, no phone_type, no classify helper)
Risk: LOW
Files WILL change: core/phone.py, models/schemas.py, routers/pos.py, routers/customers.py, routers/scan.py, core/whatsapp.py, routers/campaigns.py, tests/test_phone_normalize.py (8 files, ~50 lines)
Files WILL NOT touch: phone_match(), core/loyalty.py, core/coupon.py, core/campaign_jobs.py, core/loyalty_jobs.py, routers/auth.py, routers/whatsapp.py, routers/migration.py, routers/analytics.py, services/*, ALL frontend files, lib/constants.js
Owner decisions: ALL LOCKED (Q1-Q3 from Intake)
Docs: planning/CR_126_IMPACT_ANALYSIS_AND_IMPLEMENTATION_PLAN.md
Next: Owner approval → Implementation
```
