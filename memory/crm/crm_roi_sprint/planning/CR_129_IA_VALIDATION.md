# CR-129 — Impact Analysis VALIDATION (Planning review)

**Role:** PLANNING (READ-ONLY) · **Date:** 2026-12-06 · **Branch:** main @ 70c4aac
**Reviewed doc:** `planning/CR_129_IMPACT_ANALYSIS.md` (owner-uploaded, written by another planning agent)
**Checked against:** intake doc, `HANDOVER_2026-12-06_CR129_IMPACT_PLANNING.md`, DECISIONS_LOG, live code, UAT DB (read-only)
**Code edits:** NONE · **Mongo writes:** NONE
**Status:** `cr129_ia_closed_planning_pending`

---

## 1. Verdict

The IA is **mostly correct, but not ready for owner approval yet**. 4 BLOCKER, 8 MAJOR and 6 MINOR gaps are listed below.
Also, no Implementation Plan doc exists yet. That is the second required output in the handover.

## 2. What the IA got right (checked in code)

| Claim | Evidence |
|---|---|
| Both `_sync_mygenie_profile_fields` calls are in `mygenie_login()` | auth.py:396, 459. `login()` just calls `mygenie_login` (auth.py:107). The handover was wrong here; the IA has it right. |
| `_PROFILE_VALIDATORS` at auth.py:145, `_BILL_SETTINGS_KEYS` at auth.py:154 | Confirmed |
| `PUT /auth/profile` :162, `POST /profile/logo` :226, `GET /profile/logo/{id}` :263 | Confirmed |
| Router prefix `/pos/restaurants` (not `/api/pos`, which would double-prefix) | pos_provision.py:17, server.py:211 |
| Secret check to reuse | `_verify_provision_secret` pos_provision.py:36 (hmac compare, 500 if unset) |
| invoice_generator reads `users.bill_settings` | invoice_generator.py:209-226, 455-461 |
| Line counts | auth 503 · pos 3770 · invoice_generator 822 · server 252 · ProfilePage 326 |
| Links live top-level on `users` | customers.py:1027-1082, campaigns.py:370-378 |

## 3. Gaps

### BLOCKER (fix before owner approval)

| # | Gap | Evidence | Recommendation |
|---|---|---|---|
| G-1 | **Plaintext test password in the IA §8 S0 command** (breaks A2). The same issue is in the intake doc and the CR-129 handover. | IA line 319 | **Redacted to `***` in all 3 CR-129 docs (done).** Also: the same password is in plaintext in about 70 older memory docs and DECISIONS_LOG. Logged as an inconsistency for owner (see §5). |
| G-2 | **D-7 and D-8 are not in DECISIONS_LOG.** D-8 ("links excluded from Phase 1") goes against the intake ruling ("POS sends… links") and handover E-1. | grep DECISIONS_LOG: no entry | Owner must confirm D-7/D-8, or reverse D-8. Code check: the links are top-level fields. 0 of 49 tenants have values, and no CRM writer exists. Adding the 4 keys to the E-1 allowlist is trivial and low-risk. |
| G-3 | **Lookup key is `restaurant_id` only.** But tenant identity and the unique index are `(pos_id, restaurant_id)`. | index `uniq_users_pos_restaurant`; auth.py:366; provisioning.py:36 | Today this is safe: 49 users, only `pos_id="0001"`, no duplicate restaurant_id. But the contract must say how `pos_id` is scoped: a query param, a header, or a default of `"0001"`. Lookup = `{"pos_id", "restaurant_id"}`. |
| G-4 | **POS can change `pos_id` (D-7), which breaks identity.** The login lookup (auth.py:366) would no longer find the tenant. `users.id` stays `pos_{old}_restaurant_{rid}`. A clash with the unique index raises an unhandled DuplicateKeyError (500). The IA only gives a "document it" mitigation. | auth.py:366, provisioning.py:33 | Make `pos_id` and `restaurant_id` **read-only** in E-1. Return 400 if they are sent and differ, or ignore them. Owner must re-rule D-7 for `pos_id`. `email` is safe for login (CR-118 removed the email fallback) but needs EmailStr validation. |

### MAJOR

| # | Gap | Evidence | Recommendation |
|---|---|---|---|
| G-5 | **Release timing of view-only `/profile`.** Intake Step 3 says view-only comes *after clean validation*. The IA ships it in Phase 1. If deployed before POS has its own edit screen and pushes data, restaurants lose every way to edit profile and bill settings. | intake §Plan Step 3; DECISIONS_LOG 2026-12-06 "build and test" | Owner decides: (a) build now, deploy the ProfilePage change only at switch date (separate release), or (b) ship view-only now and accept the edit gap. |
| G-6 | **₹ is not reached for existing tenants.** The smart default only applies to empty fields. All 4 tenants with a stored currency have `"Rs."`. The invoice fallback is `"Rs."` (invoice_generator.py:214, 455). The frontend default is `"Rs."` (ProfilePage:32) and the options list includes `"Rs."` (:25). The owner ruling says "Rs. is not correct". | UAT DB read; code lines | Decide: change the fallback in invoice_generator (hotspot, covered by `test_cr129_invoice_regression.py`) plus a one-time data fix for 4 docs (owner approval needed for the DB write). Or accept "Rs." until POS pushes. |
| G-7 | **date_format list does not match.** The IA allows 3 values. The frontend offers 4 (`YYYY-MM-DD`, ProfilePage:26) and invoice_generator.py:140 renders it. | code | Use 4 values, or drop `YYYY-MM-DD` everywhere. Share the final list with POS. |
| G-8 | **No type check or normalising of incoming values.** `show_*` must be bool: a string `"false"` is truthy and would show the section. GSTIN and PAN regexes need uppercase, but POS may send lowercase or padded values. The IA does not say what happens to unknown keys (dropped or 400) or to an empty body (auth.py returns 400). | auth.py:145-161, 186-189 | Use a Pydantic model with `Optional[...]` typed fields. Apply `.strip().upper()` to gstin/pan before the regex. Silently drop unknown keys but return them in `ignored_fields`. An empty or all-blank body returns 200 with `updated:false`. |
| G-9 | **Export endpoint field list is not defined** ("all fields"). The `users` doc holds `api_key`, `password_hash`, `mygenie_token` and `meta_access_token`. The intake also needs a **bulk** export for the POS import. The IA only has a per-restaurant export. | schemas / users doc | Use an explicit allowlist: 15 business fields, `bill_settings.*`, and the 4 links. Add a bulk export (endpoint or ops script) or get an owner ruling that per-restaurant is enough. |
| G-10 | **Rejected values are not logged and writes are not audited** (intake: "CRM also validates incoming and logs bad values"). Also, `POS_REQUEST_LOGGING_MASK_HEADERS` does not include `x-pos-provision-secret`. If logging is turned on, the secret is stored in `pos_request_logs`. This already affects CR-118 today; logging is currently `false`. | backend/.env keys 33, 38 | Add `logger.warning` on 400 (field name only, never the value for PAN). Set `profile_updated_by="pos"` and `profile_updated_at` in `$set`. Add the header to the mask list as a config change (DEPLOYMENT role, owner approval). |
| G-11 | **Logo handling is not decided.** The intake says "copy from the POS S3 URL or use as-is — Planning". The IA says nothing. DB has a mix of S3 URLs and legacy `/api/auth/profile/logo/...` paths. | UAT DB read | Recommend: use as-is and accept only `https://` URLs. Keep the legacy GET route (already in the IA). |
| G-12 | **Smart-default wording is unclear.** The IA says "not set in DB". The handover says "not set in DB **and** not in payload". If `invoice_prefix` is saved as a default, it goes stale when the name changes. invoice_generator already works it out on the fly (lines 209, 461). It is also unclear whether `footer_contact` uses the DB phone or the incoming phone. | code | Merge the payload first, then fill defaults only for keys still empty. Do not save `invoice_prefix`; let invoice_generator work it out. `footer_contact` uses the phone after the merge. |

### MINOR

| # | Gap | Fix |
|---|---|---|
| G-13 | AC-5 (campaign variables update without re-login) has no V-row (handover had V-11). The heading says V-1..V-15 but the table has 16 rows. There is no V-row for "secret not configured → 500" or "empty body". | Add V-rows |
| G-14 | A 400 body of `{"detail":…, "field":…}` can't be returned through `HTTPException(detail=str)`. | Use `detail={"message":…, "field":…}` and state it in the POS brief |
| G-15 | ProfilePage line numbers are off and some elements are missing. State vars are at **80–83** (IA says 82–85). `handleLogoUpload` starts at **159** (IA says 166). The IA misses the State `<Select>` (:204), the terms `<textarea>` (:312), the `set/setB/clearError` helpers (:105–107), and the `onBlur` on pincode, FSSAI and PAN (:215, 220, 221). `toast`, `api` and `refreshUser` are only used in the save handlers, so they become unused. The IA says to keep api/refreshUser "for display", which is wrong. | Fix in the Implementation Plan |
| G-16 | The IA puts the import in the middle of server.py. The existing pattern puts the import at the top (line 17) and the include at line 211. | Follow the existing pattern |
| G-17 | Implementation Plan doc (E-0…E-8, self-test per edit) has not been produced. | Next PLANNING output |
| G-18 | Phase 3 merges two steps. Intake Step 2 (switch date) stops the login sync. Step 3 (after clean validation) removes the edit endpoints. | Keep them as 2 steps: E-6 (switch date) and E-7 (after validation) |

## 4. Facts checked (UAT DB, read-only)

`users` = 49 · all have `restaurant_id` (string) · `pos_id` ∈ {"0001"} · no duplicate restaurant_id · 5 have `bill_settings` · currency values = {"Rs."} · date_format = {"DD MMM YYYY"} · links populated = 0 · `show_gstin` types = {bool, None}.

## 5. Inconsistency to log

- **D-xx (A2):** the test owner password is in plaintext in about 70 older memory docs and in DECISIONS_LOG (2026-12-06 entry). It is redacted only in the 3 CR-129 docs so far. Owner decision needed: a project-wide redaction sweep (memory docs only).

## 6. Owner questions (needed before IA approval)

1. **G-2:** Include the 4 links fields in Phase 1? (Recommend YES.)
2. **G-3/G-4:** How is `pos_id` scoped (default `"0001"`)? Should `pos_id`/`restaurant_id` be read-only in the PUT? (Recommend YES.)
3. **G-5:** Ship view-only `/profile` in Phase 1, or hold it until switch date? (Recommend hold.)
4. **G-6:** Switch the invoice fallback to ₹ and fix the 4 `"Rs."` docs now, or wait for POS pushes?
5. **G-7:** Keep `YYYY-MM-DD` as a 4th date format? (Recommend YES; it is already supported.)
6. **G-9:** Do we need a bulk export for the POS import?

```text
PLANNING OUTPUT
Role: PLANNING       Mode: READ-ONLY held: YES
CR: CR-129           Status: cr129_ia_validated_gaps_open
Code edits made: NONE · Mongo writes: NONE
Regression plan: test_cr129_invoice_regression.py · test_cr118_provision.py · test_cr128_send_channel_resolution.py · test_synthetic_tenant_qa.py · S0
Suites missing: pos_profile.py (NEW) → E-0 test_cr129_pos_profile.py · ProfilePage.jsx → owner exception (no FE test framework)
Prereqs for IMPLEMENTATION: owner answers Q1–Q6 · IA v2 + Implementation Plan · owner "approved" · Mode Transition READ-ONLY→WRITE
```


---

## 7. Owner rulings — 2026-12-06 (verbatim: "1 yes 2 yes 3 why hold u suggets 4 yes 5 ok 6 yes")

| Q | Gap | Ruling | Effect on IA v2 |
|---|---|---|---|
| Q1 | G-2 | **YES** — links in Phase 1 | Add `einvoice_link, instagram_link, google_review_link, feedback_link` (top-level) to E-1 allowlist + export. D-8 REVERSED. |
| Q2 | G-3/G-4 | **YES** | Lookup `{"pos_id", "restaurant_id"}`, `pos_id` defaults `"0001"`. `pos_id`/`restaurant_id` NOT updatable via PUT (identity). D-7 narrowed: POS may update `email` (EmailStr) and `pos_name`, not `pos_id`. |
| Q3 | G-5 | **HOLD** (owner: "ok as recommdated") | Build + test view-only ProfilePage now; RELEASE it only on switch date (separate release). Receiver/export endpoints ship in Phase 1. |
| Q4 | G-6 | **YES** | Invoice fallback `"Rs."` → `"₹"` (invoice_generator.py:214, 455 — hotspot, gate `test_cr129_invoice_regression.py`); ProfilePage default/options → `₹`; one-time data fix for 4 `"Rs."` docs (DB write → script, owner approval at run time). |
| Q5 | G-7 | **OK** | Allowed date_format = `DD MMM YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD`. Share with POS. |
| Q6 | G-9 | **YES** | Add bulk export (all restaurants, explicit field allowlist, no secrets) for POS import. |

### Q3 explanation (why HOLD was suggested)
- Making `/profile` view-only removes the only place a restaurant can edit profile/bill settings today.
- Until POS has (a) its own edit screen and (b) live pushes to `PUT /api/pos/restaurants/{id}`, no one could change GSTIN, address, logo, footer etc. → support tickets / wrong invoices.
- Intake Step 3 already orders it "after clean validation".
- **Hold = build + test now, release the ProfilePage change on switch date.** Receiver + export endpoints still ship in Phase 1 (harmless, additive).
- Alternative (ship now): acceptable only if owner accepts the edit gap or support edits on request.

Q3 ruled HOLD 2026-12-06. All 6 questions ruled — IA v2 + Implementation Plan can start on owner go-ahead (owner: "do not start planning yet").


## 8. IA CLOSED — 2026-12-06 (owner: "ok with recommdeded update docs and decsion and close IA … do not start planning")

| Gap | Final ruling (owner accepted recommendation) |
|---|---|
| G-1 | Project-wide redaction DONE: test password masked in 69 memory docs (153 occurrences); 2 Mongo connection-string passwords also masked (CR_021 plan, QA_HANDOVER_GAP1_GAP2). Only `test_credentials.md` holds it. **New finding F-1:** password still hard-coded in 10 `backend/tests/*.py` files (code — out of PLANNING scope; register as separate item, move to `os.environ["CRM_TEST_OWNER_PASSWORD"]` via REGRESSION role). |
| G-8 | Pydantic model with typed Optional fields; `show_*` must be bool; gstin/pan `.strip().upper()` before regex; unknown keys dropped + returned as `ignored_fields`; empty/all-blank body → 200 `updated:false`. |
| G-10 | `logger.warning` on 400 (field name only, never value); `$set` adds `profile_updated_by="pos"` + `profile_updated_at`. Add `x-pos-provision-secret` to `POS_REQUEST_LOGGING_MASK_HEADERS` — **approved as separate config change (DEPLOYMENT role), not part of CR-129, not yet applied**. |
| G-11 | Logo URL used as-is; only `https://` accepted; legacy `GET /auth/profile/logo/{id}` kept. |
| G-12 | Merge payload first, then fill defaults only for keys still empty; do NOT persist `invoice_prefix` (invoice_generator derives it); `footer_contact` = post-merge phone. |
| G-13…G-18 | Fixed in IA v2 / Implementation Plan (V-rows for AC-5, 500-unset-secret, empty body; `detail={"message","field"}`; correct ProfilePage line refs + missed elements; server.py import at top; Phase 3 split E-6 switch date / E-7 after validation; Impl Plan doc). |

**All 18 gaps + 6 owner questions closed. IA gate: CLOSED.** Next: PLANNING (IA v2 + Implementation Plan) on owner go-ahead. Not started.

```text
IA GATE: CLOSED 2026-12-06
Status: cr129_ia_closed_planning_pending
Code edits: NONE · Mongo writes: NONE · Mode: READ-ONLY held: YES
Open external deps (not IA blockers): CR-118 prod deploy · POS B1 (Phase 2) · switch date (Phase 3 + view-only release)
```
