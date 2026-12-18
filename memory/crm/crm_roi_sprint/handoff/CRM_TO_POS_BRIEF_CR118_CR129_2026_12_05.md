# CRM → POS Brief — Restaurant provisioning (CR-118) + POS as data source (CR-129)

**Date:** 2026-12-05 · **From:** MyGenie CRM · **To:** MyGenie POS team

## Why
1. A CRM account and CRM token must exist the moment a restaurant is created (today only after first CRM login).
2. POS becomes the only source of restaurant profile, bill settings and links. CRM `/profile` becomes view-only.

## Security
All calls below carry a shared secret header (rec `X-POS-Provision-Secret`). CRM will share the value securely. Wrong/missing → 401.

## A. What POS must call (CRM endpoints)

### A1. `POST /api/pos/restaurants/provision` — on restaurant create (CR-118)
```json
{ "restaurant_id": "123", "pos_id": "0001", "pos_name": "MyGenie",
  "restaurant_name": "Spice Hub", "email": "owner@x.com", "phone": "9876543210" }
```
Response: `{ "user_id": "pos_0001_restaurant_123", "api_key": "...", "created": true }`
- Store `api_key`; use it for all existing `/api/pos/*` calls.
- Safe to repeat: same restaurant → same `api_key`, `created:false`.
- **One-time data fill:** POS sends the list of existing restaurants; CRM runs it.

### A2. `PUT /api/pos/restaurants/{restaurant_id}` — on any change (CR-129)
Partial JSON; send only changed fields (or all).
- Business: restaurant_name, email, phone, gstin, legal_name, state, address_line1, address_line2, city, pincode, fssai_license, pan, vat_number, pos_id, pos_name
- Bill settings: bill_logo_url (S3 URL, public, non-expiring), invoice_prefix, date_format, currency_symbol, show_gstin, show_fssai, show_sac_code, sac_code, show_customer_gstin, show_amount_in_words, show_veg_dots, show_loyalty_section, header_color, accent_color, tagline, footer_message, footer_contact, terms_and_conditions, social_instagram, social_google_review
- Links: einvoice_link, instagram_link, google_review_link, feedback_link

## B. What POS must provide (POS endpoint)
**B1. Server-side profile by restaurant_id** (shared secret, no user login) returning all fields in A2. Used by CRM to validate the import and as a backup.

## C. Validation rules (POS validates before sending; CRM rejects invalid with 400)
| Field | Rule | Example |
|---|---|---|
| GSTIN | `^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$` | 29ABCDE1234F1Z5 |
| PAN | `^[A-Z]{5}[0-9]{4}[A-Z]$` | ABCDE1234F |
| FSSAI | 14 digits | 12345678901234 |
| Pincode | 6 digits, not starting with 0 | 560001 |
| date_format | `DD MMM YYYY` / `DD/MM/YYYY` / `MM/DD/YYYY` | |
| colors | `#RRGGBB` | #F26B33 |
Blank is allowed for all. Letters uppercase.

## D. CRM defaults when POS sends empty
invoice_prefix = first 2 letters of name (else `INV`) · date_format `DD MMM YYYY` · currency `₹` · all show_* = ON · header `#2B2B2B` · accent `#F26B33` · footer_contact = phone · others blank.

## E. Rollout
1. CRM builds A1 → POS calls on create + one-time fill for existing restaurants.
2. CRM exports CRM-only data (legal name, address line 2, city, pincode, PAN, bill settings, links, logo URL) → POS imports.
3. CRM validates via B1 → fix until clean.
4. **Switch date:** POS sends via A2; CRM `/profile` becomes view-only.

## F. Needed from POS (checklist)
- [ ] Call A1 on restaurant create + one-time fill
- [ ] Call A2 on any change
- [ ] Add fields not sent today: legal_name, address_line2, city, pincode, pan, all bill settings, currency, links, logo S3 URL
- [ ] Build B1
- [ ] Apply section C validations
- [ ] Agree switch date
- [ ] CR-118: send `pos_id` (default `0001`); required fields restaurant_id, restaurant_name, email; store `api_key` from response (no CRM push); send list of existing restaurants for one-time fill
- [x] CRM default for auto-provisioned restaurants: **loyalty and WhatsApp all OFF** (restaurant turns them on later)
