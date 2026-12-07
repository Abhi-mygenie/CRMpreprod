# CR-118 AMENDMENT — Zero-touch restaurant provisioning (owner session 2026-12-05)

**Status:** `cr118_planning_plan_owner_approval_pending` (INTAKE 2026-12-05, READ-ONLY, no code/data) · **Priority:** P1 · **Risk:** CRITICAL (upgraded from HIGH — Part C: `routers/auth.py`, `routers/pos.py`; creates `users` + `api_key`) · **Blast radius:** LARGE
**Original intake:** `discovery/SESSION_2026_10_10_INTAKE_BUG038_BUG040_CR118.md` §2 (unchanged; this doc adds to it)
**Source:** INV-016 · **Sibling:** CR-129 (POS as data source; depends on this) · **POS brief:** `handoff/CRM_TO_POS_BRIEF_CR118_CR129_2026_12_05.md` (A1 = POS ask P-16)

## Why amendment, not a new CR
Owner 2026-12-05 (verbatim): *"as soon as the restaurant is created, the CRM login should be created for that, or CRM token should be created for that. So probably POS will need to call your API"*. Same intent as CR-118 (2026-10-10). Duplicate check → **DUPLICATE of CR-118** → scope merged here. A draft "CR-129 provisioning" written earlier in this session was withdrawn.

## Code reality (re-checked 2026-12-05)
- Tenant still created only on first login: `routers/auth.py` `mygenie_login` L282–450 (`users.insert_one` L441, `register_crm_token_with_pos` L444, `default_loyalty_settings` L453).
- `pos_id="0001"`, `pos_name="MyGenie"` hardcoded L354–355.
- No provision endpoint exists (`grep provision routers/` → none). Self-registration removed by CR-097 (L104) — must not return.

## Owner rulings added 2026-12-05
| # | Ruling |
|---|---|
| A-1 | POS calls CRM `POST /api/pos/restaurants/provision` on restaurant create; CRM returns `api_key` (CRM token). Idempotent. |
| A-2 | **Login fallback = Option A**: if a restaurant was never provisioned, `mygenie_login` still creates the tenant (as today); every fallback creation is logged. |
| A-3 | **One-time data fill** for existing POS restaurants without a CRM tenant (= original CR-118 catch-up (c); POS calls provision per restaurant, or POS shares a list and a CRM ops script uses the same logic). |
| A-4 | `pos_id` / `pos_name` come from the provision request (no hardcode for provisioned tenants). |
| A-5 | Two independent CRs (CR-118 first, then CR-129) + **one combined POS brief**. |
| A-6 | **Default settings for auto-provisioned restaurants = ALL OFF** (loyalty off, all WhatsApp events/auto-sends off, no event→template maps). Owner turns on later. Owner: "all off". |

## Still open (carry to Planning)
- CR-118 Q1 secret ownership/rotation (rec header `X-POS-Provision-Secret`, new secret `POS_PROVISION_SECRET`).
- ~~CR-118 Q2 default settings~~ → **RULED 2026-12-05: all OFF** (see A-6).
- Q3 catch-up throttle · Q4 visibility before activation (unchanged).
- P-1 provisioned tenant has no `password_hash` until first login (login verifies via POS) — confirm OK.
- Original scope (b) historical order/customer sync via P-8 — unchanged, still in CR-118.

## Prereqs for Planning
Regression net: Part B7 requires S0 + S1 Auth + `test_synthetic_tenant_qa.py` for `auth.py`; **no such suite found in `/app/backend/tests`** → Planning must include E-0 rebuild or owner exception.

```text
Intake complete: CR-118 AMENDED (scope A-1..A-5)
Classification: CR (feature/integration) · Severity: P1 · Risk: CRITICAL (upgraded) · Blast radius: LARGE
Duplicate check: DUPLICATE of CR-118 → merged; RELATED CR-129, CR-097, CR-110, P-8, P-16
Mode: READ-ONLY held: YES · Code edits made: NONE
Prereqs for next role: POS confirms P-16 · auth regression suite (E-0)
INTAKE GATE: CLOSED 2026-12-05 (owner: "close intake")
Next: PLANNING (impact analysis) on owner go-ahead
```
