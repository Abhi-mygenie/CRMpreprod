# HANDOVER — CR-129 Phase 1 Implementation + UAT preview wiring

**Session:** 2026-12-07 17:30 UTC → 2026-12-08 ~08:30 UTC
**Roles held:** DEPLOY-SYNC → INVESTIGATION (read-only) → IMPLEMENTATION (Phase 1, owner-approved) → INVESTIGATION (Phase 2 gaps, WhatsApp safety)
**Status at close:** `cr129_phase1_impl_complete_qa_pending`
**Git:** branch `trial2` (6ec65b7) + `main` (this push). Remote `main` had unrelated history after the pod re-sync — merged with origin/main content kept (PRD, test_reports, test_result.md, data/invoices).

---

## 0. Next agent — START HERE

1. Read this file, then `memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md`, then `memory/CR_STATUS_DASHBOARD.md`.
2. **Preview is wired to UAT Mongo** (50 POS tenants, `DB_NAME=mygenie`). See §4 before any write.
3. Pick ONE of these (owner decides):
   - **A. WhatsApp kill switch** (proposed, NOT approved yet) — §5.
   - **B. QA role on CR-129 Phase 1** — plan §V checks V-1…V-30.
   - **C. Planning role for Phase 2 E-8** — §6 lists exactly what is missing.
   - **D. Deploy** CR-118 + CR-128 + CR-129 P1 together — only on owner "approved deploy".
4. Do NOT run `cr129_fix_currency_symbol.py --apply` without owner OK for that run.

---

## 1. Owner quotes (verbatim, in order)

| # | Quote | Effect |
|---|---|---|
| 1 | "read memory/control/MYGENIE_CRM_AGENT_SYSTEM_PROMPT_v0_2.md - choose investigation role - and give status for cr 129" | Investigation status report |
| 2 | "choose implementation role - approved for phase 1 , ok ask for POS_PROVISION_SECRET will give" | Phase 1 approval + secret via secure card |
| 3 | "can you open the secret pannel for my local mongo db … try way to connect uat mongo" | UAT wiring (§4) |
| 4 | "push this to a new branch - name will be trial2" | Pushed `trial2` |
| 5 | "it should not send whats app message to any user - do the test and tell how can it resolve" | WhatsApp safety test (§5) |
| 6 | "confirm the flow - 1.we all have the data in crm 2. so we send it to pos and finalize it 3. from now on when new login or any exixting chnages comes from pos" | Flow confirmed (§7) |
| 7 | "now make session handover in details … push it to main" | This doc + push |

---

## 2. What was implemented (Phase 1, E-0…E-7) — all lines tagged `CR-129`

| Step | File | Change |
|---|---|---|
| E-0 | `backend/tests/test_cr129_pos_profile.py` NEW | 27 live-HTTP tests T-1…T-27, synthetic rid **99929** |
| E-1/E-2 | `backend/routers/pos_profile.py` NEW | `PUT /api/pos/restaurants/{rid}` (A2 receiver) · `GET /api/pos/restaurants/{rid}/export` · `GET /api/pos/restaurants/export` (bulk) |
| E-3 | `backend/server.py` | import + `include_router(pos_profile.router)` after pos_provision |
| E-4 | `backend/services/invoice_generator.py` :214, :455 | `bs.get("currency_symbol") or "₹"` |
| E-5 | `frontend/src/pages/ProfilePage.jsx` | currency options `₹`/`INR` (Rs. removed), default `₹` |
| E-6 | `backend/migrations/cr129_fix_currency_symbol.py` NEW | dry-run default; `--apply` writes Rs.→₹ |
| E-7 | `ProfilePage.jsx` + `frontend/.env` | `REACT_APP_PROFILE_MANAGED_IN_POS=false`; when `true`: amber banner `pos-managed-banner`, `<fieldset disabled>` on both cards, Save + Upload hidden |

### A2 receiver behaviour (`pos_profile.py`)
- Auth: `X-POS-Provision-Secret` via `_verify_provision_secret` (CR-118). Missing/wrong → 401. Secret unset → 500.
- Lookup `{pos_id (query, default "0001"), restaurant_id}` → 404 if none.
- Writable top-level (18): restaurant_name, email, phone, gstin, legal_name, state, address_line1/2, city, pincode, fssai_license, pan, vat_number, pos_name, einvoice_link, instagram_link, google_review_link, feedback_link.
- `bill_settings.*` restricted to `_BILL_SETTINGS_KEYS` (auth.py); written with dotted `$set` (never replaces the object).
- `null` / `""` / missing → value preserved. `pos_id`, `restaurant_id`, unknown keys → `ignored_fields`.
- Validation → 400 `{"detail":{"message","field"}}`: gstin/pincode/fssai/pan regex (gstin/pan upper-cased), EmailStr, `#RRGGBB` colours, date_format ∈ 4 values, strict booleans for `show_*`, `bill_logo_url` must start `https://`. Values never logged.
- Smart defaults only where DB blank and not in push: date_format, ₹, header/accent colours, all `show_*` true, footer_contact = phone. **invoice_prefix never defaulted.**
- Audit: `profile_updated_by="pos"`, `profile_updated_at` ISO UTC.
- Export = explicit allowlist projection (no api_key, password_hash, tokens, meta_*).

### Deviations from plan
1. Fixture email `cr129@example.com` (plan's `cr129@test.local` rejected by EmailStr).
2. T-22 reads audit fields from Mongo directly (not in export allowlist).
3. T-27 verified by export read-back (campaign `brand_data` reads users doc each send).

---

## 3. Verification evidence

```text
S0: PASS (Ruby login → /me 200 → /customers 200)
test_cr129_pos_profile      27/27  (local DB) and 27/27 again on UAT DB
test_cr118_provision        10/10  (*run with REACT_APP_BACKEND_URL=http://localhost:8001/api — suite _base() lacks /api; pre-existing)
test_cr129_invoice_regression 13/13 (+4 skip)
test_cr128_send_channel_resolution 10/10
test_synthetic_tenant_qa    14/14 (+1 skip)
FE: V-27 ₹ only · V-29 flag false editable · V-30 flag true view-only — PASS (flag reverted to false)
Preview external URL on UAT: bulk export 200, count 50, no sensitive fields; single 897 200 (21 fields); no secret 401
Testing agent: NOT run (owner paused before it) — QA role still required
```

---

## 4. Environment state (preview) — IMPORTANT

| Item | State |
|---|---|
| `MONGO_URL` (backend/.env) | **Points to UAT** (copied from secret `UAT_MONGO_URL`; platform locks MONGO_URL from the secrets card) |
| `DB_NAME` | `mygenie` |
| `POS_PROVISION_SECRET` | set via secrets card (owner) |
| `CAMPAIGN_SCHEDULER_ENABLED` | `false` |
| Daily loyalty cron (00:00 UTC) | **runs in preview too** — ran on UAT 2026-12-08 00:00 alongside UAT's own deploy (2 rows in `cron_job_logs`) |
| Synthetic tenant on UAT | rid **99929** created by the test suite (`pos_id 0001`) — UAT now 51 tenants |
| `test_credentials.md` | Ruby account added (password already present in `backend/tests/test_cr118_provision.py`) |

To revert preview to local DB: set `MONGO_URL="mongodb://localhost:27017"` in backend/.env, restart backend.

---

## 5. WhatsApp safety — tested, fix PROPOSED (not applied)

**Test:** UAT `whatsapp_message_logs` 1101 before and after full CR-129 suite on UAT; 0 "Sending WhatsApp" lines in backend logs since UAT wiring; last log in UAT is 2026-12-06. Nightly win-back reported "1181 notified" but 0 sends (no enabled win-back template).

**All sends funnel through** `core/whatsapp.py` `send_single_message` (:44) → `client.post(AUTHKEY_API_URL)` (:91). Callers: campaigns, pos.py order events + invoice (CR-128), coupons, wallet, points, feedback, loyalty jobs, whatsapp router test/resend.

**Remaining risks in preview:** (1) nightly loyalty job on UAT data; (2) POS order webhooks if pointed at preview; (3) manual send/test/resend buttons.

**Proposed (option A, awaiting owner):**
- `WHATSAPP_SEND_ENABLED` env gate at top of `send_single_message` — when not `"true"`, return a failed `SendResult` "blocked" without calling AuthKey. Preview `false`, prod `true` (must be set before deploy or prod stops sending).
- `LOYALTY_CRON_ENABLED=false` in preview to stop the duplicate nightly run.
- Option B alternative: revert preview MONGO_URL to local.

---

## 6. Phase 2 (E-8) — what is still missing

| # | Gap | Owner |
|---|---|---|
| 1 | POS B1 (`GET https://preprod.mygenie.online/api/v2/pos/restaurants/{rid}/export?pos_id=0001`) returns only 6 top-level + `bill_settings.show_customer_gstin` for 897 — expected until POS imports CRM data | POS (after initial pull) |
| 2 | Comparison rules: compare only POS-sent fields? treat ""/missing equal? CRM-only fields excluded? | Owner |
| 3 | Plan E-8 still says BLOCKED — needs URL, per-tenant loop, rules, read-only marking; owner approval | Planning agent + owner |
| 4 | Run against UAT (now possible from preview) | Implementation |

B1 auth verified: no secret 401, with `POS_PROVISION_SECRET` 200.

---

## 7. Agreed flow (owner confirmed)

1. CRM holds the data today (50 UAT tenants; sparse: gstin 28/50, legal_name 1/50, google_review_link 0/50, bill_settings 4/50).
2. **POS pulls once** via `GET /api/pos/restaurants/export?pos_id=0001` → imports → finalises (repeatable safely).
3. From then on: new restaurant = CR-118 `POST /provision` then A2 `PUT`; changes = A2 `PUT` with changed fields only.
4. Until Phase 3, login sync + `/profile` Save can still overwrite POS data → freeze or re-pull before switch date.
5. Phase 2 diff clean → owner sets switch date → Phase 3 (E-9…E-11).

Open agreements: conflict precedence on first import (suggest CRM wins), logo URLs (POS copies vs keeps CRM-hosted `/api/profile/logo/{user_id}` — that route is KEPT), pull timing/freeze window, Q129-02 mapping, Q129-12 (versioning/retry, deferred to Phase 3).

POS can test against the **preview URL** now (no deploy needed): give POS the preview URL + secret out-of-band; start with rid 99929 (A2 writes hit real UAT data).

---

## 8. Security findings (not fixed — owner action)

| ID | Finding |
|---|---|
| S-1 | UAT Mongo connection string committed in `backend/tests/test_cr085a_normalization.py:18` (public repo, since original history) |
| S-2 | `POS_PROVISION_SECRET` value in `memory/HANDOVER_2026-12-06_CR118_QA_SESSION.md:120` |
| S-3 | `JWT_SECRET` value in ~10 `memory/` docs |
| S-4 | A GitHub PAT was printed in plain text in an earlier session — revoke |
| S-5 | Ruby test password in `backend/tests/*.py` and `memory/test_credentials.md` (F-1) |
| G-10 | `POS_REQUEST_LOGGING_MASK_HEADERS` should include `x-pos-provision-secret` before enabling POS request logging |

Fix = rotate values first, then scrub files.

---

## 9. Attachments / evidence index
See `memory/crm/crm_roi_sprint/handoff/CR129_EVIDENCE_INDEX_2026_12_08.md` (all CR-129/CR-118 investigation, planning, POS reply references).

*Unauthorized changes: NONE · Mongo writes: synthetic rid 99929 on UAT + test tenants on local DB*
