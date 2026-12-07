# CRM ↔ POS Integration Brief — CR-129
## Profile, Bill Settings & Links Sync

**Date:** 2026-12-07  
**From:** CRM team (MyGenie CRM backend)  
**To:** POS team  
**Status:** All 16 questions locked. Phase 1 ready for implementation.  
**Companion to:** `CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md` (CR-118 A1 contract)

---

## 1. What CR-129 Does

CR-118 (already built) handles restaurant **creation** — POS creates a restaurant and CRM creates the matching tenant + API key.

CR-129 handles everything **after** creation — whenever a restaurant edits their name, address, tax numbers, logo, invoice settings or campaign links in POS, POS pushes those changes to CRM. CRM stores them. All invoices, WhatsApp campaigns and customer-facing communications use the CRM copy.

**Golden rule:** If POS sends a value → CRM saves it. If POS sends nothing, blank, or null → CRM keeps what it already has. **CRM never clears a field.**

---

## 2. Authentication (same as CR-118)

All A2 and B1 endpoints use the same shared secret already in use for provisioning.

```
Header: X-POS-Provision-Secret: <shared secret>
```

- Missing secret → `401`
- Wrong secret → `401`
- Secret not configured on CRM server → `500`
- Same value used for A2 (PUT) and B1 (GET export)
- Rotation procedure: same as CR-118; both systems update simultaneously

---

## 3. A2 — Profile Update Endpoint

### Route

```
PUT /api/pos/restaurants/{restaurant_id}?pos_id=0001
```

| Parameter | Location | Required | Notes |
|---|---|---|---|
| `restaurant_id` | URL path | Yes | The restaurant's numeric ID as a string |
| `pos_id` | Query param | No | Default `"0001"` for MyGenie |
| `X-POS-Provision-Secret` | Header | Yes | Shared secret |

### Full Payload (send only the fields that changed — partial updates are fine)

```json
{
  "restaurant_name": "Spice Hub Bandra",
  "email": "owner@spicehub.com",
  "phone": "9876543210",
  "legal_name": "Spice Hub Foods Pvt Ltd",
  "gstin": "27ABCDE1234F1Z5",
  "pan": "ABCDE1234F",
  "vat_number": "MH-VAT-12345",
  "fssai_license": "10012345678901",
  "address_line1": "Shop 4, Ground Floor",
  "address_line2": "Palm Avenue",
  "city": "Mumbai",
  "state": "Maharashtra",
  "pincode": "400050",
  "pos_name": "MyGenie",
  "einvoice_link": "https://einvoice.example.com/spicehub",
  "instagram_link": "https://instagram.com/spicehub",
  "google_review_link": "https://g.page/spicehub/review",
  "feedback_link": "https://feedback.example.com/spicehub",
  "bill_settings": {
    "invoice_prefix": "INV-",
    "currency_symbol": "₹",
    "date_format": "DD MMM YYYY",
    "header_color": "#2B2B2B",
    "accent_color": "#F26B33",
    "bill_logo_url": "https://s3.amazonaws.com/mygenie-prod/logos/spicehub.png",
    "tagline": "Fresh food, great experience",
    "footer_message": "Thank you for dining with us!",
    "footer_contact": "9876543210",
    "terms_and_conditions": "All prices are inclusive of GST.",
    "sac_code": "996331",
    "show_gstin": true,
    "show_fssai": true,
    "show_sac_code": false,
    "show_loyalty_section": true,
    "show_veg_dots": true,
    "show_amount_in_words": true,
    "show_customer_gstin": false,
    "social_instagram": "https://instagram.com/spicehub",
    "social_google_review": "https://g.page/spicehub/review"
  }
}
```

### Field Reference

#### Top-level fields

| Field | Type | Validation | Notes |
|---|---|---|---|
| `restaurant_name` | string | non-empty string | Display name on invoices |
| `email` | string | valid email format | Business contact email (not login credential) |
| `phone` | string | string | Contact number; also auto-fills `footer_contact` if blank |
| `legal_name` | string | string | Registered legal name (GST certificate) |
| `gstin` | string | 15-char GST format; auto-uppercased | Blank is allowed |
| `pan` | string | 10-char PAN format; auto-uppercased | Blank is allowed |
| `vat_number` | string | string | VAT registration |
| `fssai_license` | string | 14-digit string | Stored as string to retain leading zeros |
| `address_line1` | string | string | |
| `address_line2` | string | string | |
| `city` | string | string | |
| `state` | string | string | |
| `pincode` | string | 6-digit string | Stored as string to retain leading zeros |
| `pos_name` | string | string | POS brand name |
| `einvoice_link` | string | string | Used in campaigns |
| `instagram_link` | string | string | Used in campaigns |
| `google_review_link` | string | string | Used in campaigns |
| `feedback_link` | string | string | Used in campaigns |

#### `bill_settings` fields (nested dict)

| Field | Type | Validation | Notes |
|---|---|---|---|
| `invoice_prefix` | string | string | Stored but invoice engine derives it on the fly; changes affect future invoices only |
| `currency_symbol` | string | string | Default: `₹` on first push |
| `date_format` | string | one of: `DD MMM YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD` | Default: `DD MMM YYYY` |
| `header_color` | string | `#RRGGBB` hex | Default: `#2B2B2B` |
| `accent_color` | string | `#RRGGBB` hex | Default: `#F26B33` |
| `bill_logo_url` | string | must start with `https://` | Use as-is from POS storage; CRM does not re-validate size or type |
| `tagline` | string | string | Printed under restaurant name |
| `footer_message` | string | string | Bottom of invoice |
| `footer_contact` | string | string | Auto-filled from `phone` on first push if blank |
| `terms_and_conditions` | string | string | Printed on invoice |
| `sac_code` | string | string | SAC code value |
| `show_gstin` | boolean | real JSON `true`/`false` | String `"true"` / `"false"` → 400 |
| `show_fssai` | boolean | real JSON `true`/`false` | |
| `show_sac_code` | boolean | real JSON `true`/`false` | |
| `show_loyalty_section` | boolean | real JSON `true`/`false` | |
| `show_veg_dots` | boolean | real JSON `true`/`false` | |
| `show_amount_in_words` | boolean | real JSON `true`/`false` | |
| `show_customer_gstin` | boolean | real JSON `true`/`false` | |
| `social_instagram` | string | string | Footer social link |
| `social_google_review` | string | string | Footer social link |

### Fields CRM Ignores (identity — cannot be updated via A2)

```
pos_id, restaurant_id
```
If sent in the body, they are silently ignored and returned in `ignored_fields`. No error.

### Unknown Fields

Any key not in the allowlist above is silently dropped and returned in `ignored_fields`.

---

## 4. Data Rules (all locked)

| Rule | Behaviour |
|---|---|
| **Omitted key** | CRM keeps the existing value. No change. |
| **Empty string `""`** | CRM keeps the existing value. No change. |
| **`null`** | CRM keeps the existing value. No change. |
| **Non-empty string** | CRM overwrites with the new value. |
| **Boolean `true` / `false`** | Saved as-is. Must be real JSON boolean. |
| **Boolean `null`** | Treated like any other `null`: CRM keeps the existing value. Send real `true`/`false` to change it. |
| **Empty body / all-blank body** | `200` with `"updated": false`. No DB write. |
| **First-push smart defaults** | On the very first push to a tenant, CRM fills any fields still empty: `currency_symbol=₹`, `date_format=DD MMM YYYY`, all `show_*=true`, `header_color=#2B2B2B`, `accent_color=#F26B33`, `footer_contact=phone` (if phone is present). `invoice_prefix` is NOT auto-filled. |

---

## 5. Success Response

```json
{
  "updated": true,
  "user_id": "pos_0001_restaurant_123",
  "updated_fields": ["restaurant_name", "bill_settings.currency_symbol"],
  "ignored_fields": []
}
```

If nothing changed (empty / all-blank body):
```json
{
  "updated": false,
  "user_id": "pos_0001_restaurant_123",
  "updated_fields": [],
  "ignored_fields": []
}
```

---

## 6. Error Responses

| HTTP | Trigger | Body |
|---|---|---|
| `401` | Missing or wrong `X-POS-Provision-Secret` | `{"detail": "Invalid provision secret"}` |
| `404` | `(pos_id, restaurant_id)` not found in CRM | `{"detail": "Restaurant not found"}` |
| `400` | Validation failure on a field | `{"detail": {"message": "Invalid GSTIN format (expected 15-char, e.g. 29ABCDE1234F1Z5)", "field": "gstin"}}` |
| `500` | Secret not configured on CRM server | `{"detail": "Provision secret not configured"}` |

**Validation error examples:**

```json
{ "detail": { "message": "Invalid GSTIN format (expected 15-char, e.g. 29ABCDE1234F1Z5)", "field": "gstin" } }
{ "detail": { "message": "Invalid PAN format (e.g. ABCDE1234F)", "field": "pan" } }
{ "detail": { "message": "Colour must be #RRGGBB hex", "field": "header_color" } }
{ "detail": { "message": "date_format must be one of: DD MMM YYYY, DD/MM/YYYY, MM/DD/YYYY, YYYY-MM-DD", "field": "date_format" } }
{ "detail": { "message": "show_gstin must be a boolean (true or false)", "field": "show_gstin" } }
{ "detail": { "message": "bill_logo_url must start with https://", "field": "bill_logo_url" } }
{ "detail": { "message": "Invalid email format", "field": "email" } }
```

---

## 7. B1 — CRM Export Endpoints (CRM → POS)

Use these to fetch what CRM currently holds before the first import or for validation.

### Single restaurant export

```
GET /api/pos/restaurants/{restaurant_id}/export?pos_id=0001
Header: X-POS-Provision-Secret: <shared secret>
```

**Response:**

```json
{
  "pos_id": "0001",
  "restaurant_id": "123",
  "restaurant_name": "Spice Hub Bandra",
  "email": "owner@spicehub.com",
  "phone": "9876543210",
  "legal_name": "Spice Hub Foods Pvt Ltd",
  "gstin": "27ABCDE1234F1Z5",
  "pan": "ABCDE1234F",
  "vat_number": "",
  "fssai_license": "",
  "address_line1": "Shop 4, Ground Floor",
  "address_line2": "",
  "city": "Mumbai",
  "state": "Maharashtra",
  "pincode": "400050",
  "pos_name": "MyGenie",
  "einvoice_link": "",
  "instagram_link": "",
  "google_review_link": "",
  "feedback_link": "",
  "bill_settings": {
    "currency_symbol": "₹",
    "date_format": "DD MMM YYYY",
    "header_color": "#2B2B2B",
    "accent_color": "#F26B33",
    "bill_logo_url": "https://s3.amazonaws.com/mygenie-prod/logos/spicehub.png",
    "invoice_prefix": "INV-",
    "tagline": "",
    "footer_message": "",
    "footer_contact": "9876543210",
    "terms_and_conditions": "",
    "sac_code": "",
    "show_gstin": true,
    "show_fssai": true,
    "show_sac_code": false,
    "show_loyalty_section": true,
    "show_veg_dots": true,
    "show_amount_in_words": true,
    "show_customer_gstin": false,
    "social_instagram": "",
    "social_google_review": ""
  }
}
```

**Never returned:** `api_key`, `password_hash`, `mygenie_token`, `meta_access_token`, any WhatsApp credential.

### Bulk export (all restaurants for a POS)

```
GET /api/pos/restaurants/export?pos_id=0001
Header: X-POS-Provision-Secret: <shared secret>
```

**Response:**

```json
{
  "count": 49,
  "restaurants": [
    { ... same shape as single export ... },
    { ... },
    ...
  ]
}
```

---

## 8. Tenant Identity Rules

| Rule | Detail |
|---|---|
| Lookup key | `(pos_id, restaurant_id)` — both required |
| `pos_id` default | `"0001"` (MyGenie's POS ID) |
| `restaurant_id` type | String. All CRM tenants confirmed as string. |
| Cross-POS protection | A request with `pos_id="0002"` will get `404` for MyGenie restaurants |
| Identity in body | `pos_id` and `restaurant_id` in the request body are silently ignored |
| No duplicate creation | A2 only updates. It never creates a new tenant. |

---

## 9. Invoice Behaviour

| Question | Answer |
|---|---|
| When do changes take effect? | The next invoice generated after the update. |
| Are historical invoices (S3 PDFs) regenerated? | **No.** Existing PDFs in S3 are never touched. |
| Are existing invoice token links broken? | **No.** Links are permanent S3 URLs. |
| `invoice_prefix` changes — do they renumber orders? | **No.** The prefix only appears on the next new invoice. Order sequences are not touched. |
| Currency default if no value set | `₹` (never `Rs.`) |

---

## 10. New Tenant Defaults (from CR-118 Q2 ruling)

When CRM creates a new tenant at provisioning time, all features start **OFF**:

- Loyalty: **OFF**
- WhatsApp events: **OFF**
- WhatsApp auto-sends: **OFF**
- All template mappings: **none**

The restaurant enables these manually from the CRM dashboard after creation.

---

## 11. Rollout Phases

| Phase | What happens | Trigger |
|---|---|---|
| **Phase 1** (build now) | A2 `PUT` and B1 `GET` export endpoints live. CRM profile page still editable by restaurant in CRM. POS can start pushing updates. | CR-118 live in production |
| **Phase 2** | CRM runs a comparison script: POS B1 ↔ CRM for every restaurant. Prints a diff report. No DB changes. | POS delivers their own profile-fetch API (B1 on POS side) |
| **Phase 3 — switch date** | CRM stops copying profile data at login. CRM profile page becomes **view-only** with a "Managed in POS" banner. | Owner + POS approve clean diff report. Owner sets the date. |
| **Phase 3 — cleanup** | CRM removes the old profile edit endpoints entirely. | After Phase 3 switch-date is stable. |

**Phase 1 is independent.** POS can start sending `PUT` updates as soon as Phase 1 is deployed, without waiting for Phase 2 or 3.

---

## 12. Known Open Points

| # | Item | Status |
|---|---|---|
| Q129-02 | Full sample payload | CRM provides this document as the payload reference. POS to confirm field mapping against their schema. |
| Q129-12 | Versioning / retry ordering | Known gap. Not needed for Phase 1. To be agreed before Phase 3 (switch date). |
| Phase 2 | POS profile-fetch API (B1, POS side) | Needed for the comparison script. POS to provide URL, auth and response shape when ready. |
| Phase 3 | Switch date | Owner + POS teams agree after Phase 2 diff is clean. |

---

## 13. Transport

- HTTPS only. No redirects.
- Connect timeout: 3 seconds. Overall timeout: 10 seconds.
- No automatic HTTP retry on CRM side. A timeout is an **unknown** outcome — POS should check the export endpoint before retrying a PUT.
- Do not paste the shared secret into chat, documents, screenshots or source control.

---

*End of CR-129 POS Brief — 2026-12-07*  
*All 16 integration questions locked. Phase 1 ready for implementation approval.*
