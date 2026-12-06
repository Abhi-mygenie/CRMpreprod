# CR-126 — Indian Landline Phone Number Support

**Date Registered**: 2026-11-02
**Reporter**: Owner (investigation during CAFE 103 data quality review)
**Classification**: CR (feature — additive detection in existing normalizer)
**Severity**: P2
**Risk**: LOW
**Duplicate check**: DISTINCT (CR-085 built the normalizer for mobile only; CR-124 extended it for international mobile; neither handles Indian landlines. No existing CR or BUG references landlines.)
**No application code changed. No data written.**

---

## 1. Problem Statement

Indian landline numbers are rejected by the CRM. `normalize_phone()` applies the India mobile rule (`digits[0] in "6789"`) to ALL +91 numbers — landlines start with 0-5 (STD code prefix) and always fail. Restaurants in areas like Shimla, where hotel front desks and corporate clients call from landlines, lose identity tracking for repeat customers.

**Live reproduction (2026-11-02, preprod)**:

| Input | Result | Expected |
|---|---|---|
| `normalize_phone("01772654157", "+91")` | `status=invalid` ❌ | Accepted as landline |
| `normalize_phone("1772804848", "+91")` | `status=invalid` ❌ | Accepted as landline |
| `normalize_phone("01124567890", "+91")` | `status=invalid` ❌ | Accepted as landline (Delhi) |
| `normalize_phone("02226543210", "+91")` | `status=invalid` ❌ | Accepted as landline (Mumbai) |
| `normalize_phone("9876543210", "+91")` | `status=ok` ✅ | Correct — mobile |

---

## 2. Root Cause

**File**: `core/phone.py:58-59` — India validation:

```python
if cc == INDIA_CC:
    valid = len(digits) == 10 and digits[0] in "6789" and len(set(digits)) > 1
```

This rule is correct for **mobile** numbers (TRAI: Indian mobiles start with 6-9). But Indian landlines follow a different format:

| Format | Example | Area | Total digits |
|---|---|---|---|
| `0` + 2-digit STD + 8 local | `01124567890` | Delhi (011) | 11 |
| `0` + 3-digit STD + 7 local | `01772654157` | Shimla (0177) | 11 |
| `0` + 4-digit STD + 6 local | `08045678901` | Bangalore (080) | 10-11 |
| Without leading `0` | `1772804848` | Shimla (stored form) | 10 |

The leading `0` is the **trunk prefix** for local dialing — not part of the subscriber number. After stripping `0`, the stored number is the STD code + local number (10 digits for most, 8-10 for some).

No code exists anywhere in the CRM for landline detection, storage, or handling. `phone_type` field does not exist.

---

## 3. Evidence (live data probe, 2026-11-02)

### 3.1 CAFE 103 (restaurant_644) — Shimla

| Customer | Phone | Visits | Spent | What it is |
|---|---|---|---|---|
| "Unknown" | `01772654157` | **218** | **₹1,46,037** | Shimla landline — likely hotel front desk or corporate. Top customer by visits. |
| "THE OBEROI CECIL SHIMLA" | `1772804848` | 5 | **₹1,63,732** | Shimla landline — The Oberoi Cecil hotel. ₹1.6L in 5 visits. |

These 2 customers have **223 combined visits and ₹3.1 lakh spent** — they are active, high-value, repeat customers. Today they are stored with `phone_invalid` not set (pre-CR-085 data), but any future order from these numbers would be treated as guest orders (no loyalty, no identity).

### 3.2 All tenants — full non-mobile picture

| Category | Count | Tenants | Visits | Spent | Description |
|---|---|---|---|---|---|
| Non-mobile-prefix customers total | 158 | 16 | 1,041 | ₹8.51L | All customers with phone starting 0-5 |
| → **Likely real Indian landlines** | ~5-10 | 2-3 | ~230 | ~₹3.2L | CAFE 103 Shimla numbers + a few others |
| → International mobiles without cc | 4 | 1 (Palm House) | 9 | — | UK/Israeli/Australian mobiles entered with leading `0` instead of `+44`/`+972`/`+61` |
| → Placeholder/sequential | 32 | 10 | ~50 | — | `0000000000`, `1000000001`-`1000000019`, `1234567890` etc. — staff-invented table/room IDs |
| → Other junk | 64 | 12 | ~100 | — | Random digits, typos, test data |

**Only CAFE 103 has confirmed real landlines with significant business value.** Palm House has international mobiles misclassified (separate problem, handled by CR-085-B + CR-124). Most other non-mobile numbers are test/placeholder data.

### 3.3 Who is affected going forward

Any restaurant in a location where guests or corporate clients give **landline numbers** instead of mobile:
- **Hill station hotels** (Shimla, Manali, Mussoorie, Ooty) — corporate bookings via landline
- **Business hotels** — corporate clients give office landlines
- **Catering / B2B** — businesses give their landline as contact

With CR-085 and CR-124 now live, **new** landline entries via POS would be flagged `phone_invalid: true` (POS path) or rejected 422 (CRM UI path). Before CR-085 they were accepted silently.

---

## 4. Blast Radius

**SMALL** — additive detection inside the existing normalizer. No existing mobile phone behavior changes.

| Area | Impact |
|---|---|
| `core/phone.py` | Add landline detection branch inside the `cc == INDIA_CC` block (~15 lines) |
| Write paths (POS, CRM, Scan, Sync, Import) | Store `phone_type` from normalizer alongside `phone`/`country_code` (additive key in existing `$set` dicts, ~10 lines across 5 files) |
| `core/whatsapp.py` | Skip WhatsApp send for `phone_type == "landline"` (2 lines, same pattern as `phone_invalid` check) |
| `models/schemas.py` | Add `phone_type: Optional[str] = None` on `Customer` (1 line) |
| `routers/campaigns.py` | Audience count shows `landline_excluded` (additive, ~5 lines) |
| Frontend display | Optional: small "Landline" label next to phone number (~3 lines, cosmetic) |
| **Mobile phone validation** | **UNCHANGED** — `digits[0] in "6789"` rule stays for +91 mobile |
| **International phone handling** | **UNCHANGED** — CR-124 logic untouched |
| **UI inputs (country code dropdown, phone field)** | **UNCHANGED** — landlines are Indian (+91), STD code is part of the phone number, not a separate field. User selects +91 and types the full landline. No new dropdown, no new input field. |

---

## 5. What Breaks vs What Works for Landline Customers

| CRM Feature | Works? | Why |
|---|---|---|
| Customer identity (find-or-create) | ✅ | `phone_match()` matches by `(user_id, phone, cc)` — works for any phone format |
| Loyalty points earn | ✅ | Points awarded on order — phone type irrelevant |
| Loyalty points redeem | ✅ | Redemption checks balance — phone type irrelevant |
| Coupons | ✅ | Coupon validation/usage — phone type irrelevant |
| Customer list / search | ✅ | Regex search on `phone` field — works for any digits |
| Customer detail page | ✅ | Displays stored phone — works for any format |
| Invoice / e-bill | ✅ | Invoice generated on order — phone type irrelevant |
| Analytics / dashboard | ✅ | Aggregates from orders — phone type irrelevant |
| CSV export / import | ✅ | Phone stored as string — works for any format |
| **WhatsApp send** | ❌ **Excluded** | Landlines cannot receive WhatsApp — silently skipped |
| **WhatsApp campaign audience** | ❌ **Excluded** | Landline customers auto-excluded from send count |
| **Scan & Order (QR)** | ❌ **Not applicable** | Customers don't scan QR with a landline — they give it verbally to cashier |

---

## 6. UI Impact Assessment

**Zero UI restructuring needed.** Probed all 4 phone input surfaces:

| Surface | File | Current UI | Landline behavior | Change needed? |
|---|---|---|---|---|
| Add Customer modal | `CustomersPage.jsx:1888-1917` | `[🇮🇳 +91 ▾] [phone input, maxLength=15]` | User keeps +91, types `01772654157` | **NO** |
| Edit Customer modal (list) | `CustomersPage.jsx:2428-2454` | Same dropdown + input | Same flow | **NO** |
| Edit Customer modal (detail) | `CustomerDetailPage.jsx:1160-1187` | Same dropdown + input | Same flow | **NO** |
| QR Registration | `CustomerRegistrationPage.jsx:72-99` | Same dropdown + input | Same flow (though unlikely — QR is for diners, not landline callers) | **NO** |
| Phone display (table) | `CustomersPage.jsx:1591` | Shows `+cc phone` for non-+91, `phone` for +91 | Landline shows as `01772654157` (stored digits) | **NO** (optional "Landline" label is cosmetic) |
| Phone display (detail) | `CustomerDetailPage.jsx:301` | Same pattern | Same | **NO** |
| Country code constants | `lib/constants.js:4-13` | 8 country codes with flags | **NO CHANGE** — landlines use +91, not a new code | **NO** |

---

## 7. Dependencies & Conflicts

| Item | Status | Impact |
|---|---|---|
| CR-085 (canonical phone) | 🟢 CLOSED | CR-126 adds a new branch INSIDE the normalizer CR-085 built. Must preserve mobile behavior. |
| CR-124 (international phone) | 🟢 CLOSED | CR-126 adds landline detection BEFORE the international path. No conflict — international detection triggers on non-+91 cc. |
| CR-100 (null-cc tolerance) | 🟢 CLOSED | `phone_match()` unchanged — landlines match the same way as mobile. |
| DQ-1 CR-113 (logging) | 📋 NOT STARTED | CR-126 `phone_type` field should be included in DQ logging. Recommend shipping together. |
| DQ-1 CR-114 (snapshot) | 📋 NOT STARTED | Snapshot metrics should distinguish mobile vs landline counts. |
| DQ-1 CR-085-B (cleanup) | 📋 NOT STARTED | Cleanup should re-run normalizer with landline detection, so the 2 CAFE 103 records get tagged `phone_type: "landline"` instead of staying untagged. |

---

## 8. Owner Questions

| # | Question | Options | Recommendation |
|---|---|---|---|
| **Q1** | Accept Indian landlines as valid customer identity? | **(a) Yes — accept, tag as `phone_type: "landline"`, exclude from WhatsApp** · (b) No — keep rejecting as invalid | **(a)** — ₹3.1L of identified business at CAFE 103 alone |
| **Q2** | Ship timing — with DQ-1 Wave A or separately? | **(a) With DQ-1 Wave A** (same files, ~30 lines extra, snapshot + logging benefit immediately) · (b) Separate CR after DQ-1 | **(a)** — avoids re-classifying landlines as "junk" in the DQ snapshot and then correcting later |
| **Q3** | Existing CAFE 103 landline customers (223 visits, ₹3.1L) — backfill `phone_type: "landline"` in CR-085-B, or let the next order auto-tag? | **(a) Backfill in 085-B** · (b) Next order auto-tags | **(a)** — so they're correctly classified from day one of DQ reporting |

---

## 9. Effort Estimate

| Scope | Hours |
|---|---|
| `core/phone.py` — landline detection + `phone_type` return value | ~1.5h |
| Write paths — store `phone_type` (5 files, additive key) | ~1h |
| WhatsApp skip + campaign audience exclude | ~30min |
| Schema + optional frontend label | ~30min |
| Unit tests (landline accepted, mobile unchanged, junk still rejected) | ~1h |
| **Total** | **~4.5h** |

---

```
Intake complete: CR-126
Classification: CR (feature — additive landline detection in phone normalizer)
Severity: P2
Risk: LOW
Duplicate check: DISTINCT (no existing CR/BUG for landlines; CR-085/CR-124 are mobile-only)
Evidence: captured (preprod DB probe: 2 real landlines at CAFE 103, 223 visits, ₹3.1L; normalize_phone rejects all 4 tested landline formats)
Blast radius: SMALL (additive branch in normalizer, no mobile behavior change, no UI change)
Docs updated: CR_STATUS_DASHBOARD.md (pending), BUG_REGISTRY_CAMPAIGNS.md (N/A — this is a CR not a bug), discovery/CR_126_INDIAN_LANDLINE_PHONE_SUPPORT_INTAKE.md
Next: Owner answers Q1-Q3 → Planning (Impact Analysis + Implementation Plan)
```

---

## 10. Owner Rulings — LOCKED 2026-11-02

| # | Question | Ruling | Source |
|---|---|---|---|
| **Q1** | Accept Indian landlines as valid identity? | **(a) Yes — accept, tag, exclude from WhatsApp** | Owner: "1 a" |
| **Q2** | Ship timing? | **Standalone CR before DQ-1** (not bundled into Wave A) | Owner: "we should ideally do before DQ1 as separate CR" |
| **Q3** | Backfill existing landline records? | **Yes, but in DQ-1 Wave C (CR-085-B), NOT in CR-126** | Owner: "yes backfill be required but data correction should not be part of this CR — data correction is in DQ wave" |

### Execution sequence (locked):
```
CR-126 (standalone) → QA → smoke → production deploy
         ↓
DQ-1 Wave A (CR-113/114/115/110) — snapshot sees landlines as valid
         ↓
DQ-1 Wave B (CR-116) — report correctly categorises landlines
         ↓
DQ-1 Wave C (CR-085-B) — backfills phone_type:"landline" on existing records
```

### Scope boundary (locked):
- ✅ CR-126: normalizer code + write paths + WhatsApp skip + schema + campaign exclude + tests
- ❌ NOT CR-126: data backfill (→ 085-B), UI restructuring (none needed), DQ logging (→ CR-113)

---

## INTAKE GATE: CLOSED (2026-11-02)

All owner decisions locked. Intake complete. Next: Planning (Impact Analysis + Implementation Plan).

```
Intake complete: CR-126
Classification: CR (feature — additive landline detection in phone normalizer)
Severity: P2
Risk: LOW
Duplicate check: DISTINCT
Evidence: captured (preprod DB probe + normalize_phone rejection tests)
Blast radius: SMALL
Docs updated: CR_126_INDIAN_LANDLINE_PHONE_SUPPORT_INTAKE.md · CR_STATUS_DASHBOARD.md · DECISIONS_LOG.md
Next: Planning (Impact Analysis + Implementation Plan)
```
