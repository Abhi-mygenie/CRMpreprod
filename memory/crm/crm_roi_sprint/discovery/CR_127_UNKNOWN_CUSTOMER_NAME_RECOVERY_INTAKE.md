# CR-127 — "Unknown" Customer Name Recovery (backfill from order history + forward fix in order sync)

**Date Registered**: 2026-11-02
**Reporter**: Owner ("what about customers whose name is registered as unknown, how will those be handled")
**Classification**: CR (data quality: one-time backfill plus a small forward code fix)
**Severity**: P2
**Risk**: MEDIUM (it writes customer names across tenants; the code part is LOW)
**Duplicate check**: RELATED, not a duplicate. BUG-020, BUG-021 and BUG-022 handle Unknown names only going forward. No existing CR backfills names. CR-085-B is about phone and cc, and CR-087 is about duplicates.
**No application code changed. No data written. The probe below was read-only.**

---

## 1. Problem Statement
38 % of all customers (3,776 of 9,996) have the name `"Unknown"`, a blank name, or `"Customer XXXX"`. These placeholders come from customer migration (`routers/customers.py:376`) and from POS auto-create (`routers/pos.py:732`). The existing fixes only replace the name when that customer places a **new realtime POS order** with a name (BUG-021). Customers who don't come back stay "Unknown" forever. Their real name often sits unused on their already-linked orders.

## 2. Existing coverage (code reality)
| Item | What it does | Covers backfill? |
|---|---|---|
| BUG-020 (`core/whatsapp.py:310`, `whatsapp_variables.py:40`) | WhatsApp sends "Guest" instead of "Unknown" | No (display only) |
| BUG-021 (`routers/pos.py:1552`) | A realtime POS order with `cust_name` overwrites the name | No (forward, realtime only) |
| BUG-022 (`routers/customers.py:36` `_is_placeholder_name`, `:497/:506`) | Customer re-sync overwrites only placeholder names | No (forward, only if the POS master has a name) |
| **Gap G-N1**: order sync (`routers/migration.py:192, 231`) | Stores `cust_name` on the order but **never updates a placeholder customer name** | **Gap** |
| **Gap G-N2**: historical data | No script backfills names from linked orders | **Gap** |

## 3. Evidence (preprod `mygenie`, read-only, 2026-11-02)
| Metric | Value |
|---|---|
| Customers total | 9,996 |
| Placeholder name (Unknown / blank / "Customer …") | **3,776 (38 %)** |
| …with visits > 0 | 2,912 |
| …with ≥1 linked order | 2,912 |
| **…recoverable: a linked order has a real `cust_name`** | **2,901 (77 % of the placeholders)** |
| …only one distinct name on their orders | 2,900 |
| …conflicting names | 1 (`"Harsh flutter"` vs `"Harsh flutter None"`, a string-join junk suffix) |
| No name source (needs review or stays "Guest") | 875 |

Top tenants:
| Tenant | Placeholder / total | Visits | Spent |
|---|---|---|---|
| restaurant_689 | 1,388 / 3,465 | 678 | ₹3.05L |
| restaurant_634 (Hungry Keya) | 938 / 949 | 1,162 | ₹4.20L |
| restaurant_510 | 744 / 758 | 925 | ₹3.18L |
| restaurant_687 | 385 / 403 | 440 | ₹1.50L |
| restaurant_644 (CAFE 103) | 75 / 346 | 529 | ₹6.11L |

Caveats for Planning:
- `cust_name` can carry junk suffixes like `" None"` from the f_name/l_name join.
- Some placeholder customers are landlines, placeholder phones or shared numbers (CR-126 addendum). For example, CAFE 103 `01772654157` has 218 visits and may have many different guest names. A "single most-recent name" could be wrong for shared or front-desk numbers.
- Duplicate groups (CR-087) may hold a real name on one twin and "Unknown" on the other. The merge order matters.

## 4. Proposed scope (for Planning to confirm)
- **(a) Forward fix (code):** in order sync (`migration.py`), when the linked customer has a placeholder name and the order has a real `cust_name`, set the name (same guard as BUG-022). Also strip `" None"` and `"None "` junk in the name join.
- **(b) Backfill (data):** for each tenant, set the name from linked orders using the rule chosen in Q1. Change placeholder names only and never overwrite a real name. Use CR-117 audit, archive and rollback, and CR-116 approval per restaurant.
- **(c) Report:** CR-116 adds a sheet listing proposed name, source order and conflict flag, plus the 875 customers with no source name.
- **(d) Metric:** CR-114 snapshot adds `placeholder_name_count`.

Out of scope: inventing names, calling the POS API for names, UI changes (BUG-020 already shows "Guest").

## 5. Blast radius
**MEDIUM.** The code is a single guarded branch in `migration.py` order sync plus a name-cleanup helper. The data part is up to 2,901 customer `name` writes across tenants. Names drive WhatsApp greetings, search, export and the POS display.

## 6. Dependencies & conflicts
| Item | Relation |
|---|---|
| CR-113/114 (Wave A G2) | (d) is a small add to CR-114. The (a) edit touches the same `migration.py` order loop as CR-113 → land it after or with G2 |
| CR-115 (Wave A G3) | Same `migration.py` loop → order G2 → G3 → CR-127(a), or fold into G2 |
| CR-116 / CR-117 (Waves B/C) | (b) needs both: the approval sheet plus the runner with audit and rollback |
| CR-087 (dup merge) | Run name backfill **after** the merge, so the merged survivor gets the best name |
| CR-126 | Landline and placeholder phones are likely multi-person → owner rule Q3 |

## 7. Owner Questions
| # | Question | Options | Recommendation |
|---|---|---|---|
| **Q1** | Which order name wins? | (a) most recent order · (b) most frequent · (c) only if all orders agree | **(b) most frequent, ties broken by most recent** |
| **Q2** | Where does the forward fix (a) ship? | (a) fold into Wave A G2 with CR-113 (same file) · (b) standalone after Wave A | **(a)** stops new "Unknown" names from today |
| **Q3** | Shared or landline or placeholder phones (several distinct names) | (a) skip and list for review · (b) apply the most frequent name anyway | **(a) skip and review** |
| **Q4** | Backfill placement | (a) Wave C after CR-087 merge, with CR-116 approval · (b) earlier, separate | **(a)** |
| **Q5** | 875 customers with no name source | (a) leave as is (WhatsApp shows "Guest") · (b) set to "Guest" in the DB | **(a)** keeps the placeholder detectable |

## 8. Effort estimate
| Scope | Hours |
|---|---|
| (a) forward fix + junk-suffix cleanup + tests | ~1.5h |
| (b) backfill action in the CR-117 runner (dry-run, audit, rollback) | ~2.5h |
| (c) CR-116 sheet | ~1h |
| (d) CR-114 metric | ~0.5h |
| **Total** | **~5.5h** |

---

```
Intake complete: CR-127
Classification: CR (data quality — Unknown name backfill + order-sync forward fix)
Severity: P2
Risk: MEDIUM (data write across tenants; code LOW)
Duplicate check: RELATED (BUG-020/021/022 forward-only; no backfill CR exists)
Evidence: captured (3,776 placeholder names; 2,901 recoverable from linked orders; 875 no source)
Blast radius: MEDIUM
Docs updated: discovery/CR_127_UNKNOWN_CUSTOMER_NAME_RECOVERY_INTAKE.md · CR_STATUS_DASHBOARD.md · DECISIONS_LOG.md · PRD.md
Next: Owner answers Q1–Q5 → Planning (Impact Analysis + Implementation Plan)
```

---

## 9. Owner Rulings — LOCKED 2026-11-02
| # | Question | Ruling |
|---|---|---|
| **Q1** | Which order name wins? | **Most recent order's name.** Owner note: **"customer is always at restaurant level"**. Names are resolved only from that customer's own orders within the same tenant (`user_id`). They are never taken from other restaurants, even when the phone number is the same. |
| **Q2** | Forward fix placement | **Inside Wave A Group 2** (with CR-113, same `migration.py` loop) |
| **Q3** | Shared, landline or placeholder phones with several names | **Apply anyway, using the most frequent name** (no skip and no review list) |
| **Q4** | Backfill placement | **Wave C, after the CR-087 duplicate merge**, with CR-116 approval per restaurant and CR-117 audit and rollback |
| **Q5** | 875 with no name source | **Leave as is** (WhatsApp keeps showing "Guest") |

### Resulting name rule (for Planning)
1. Scope = one customer inside one restaurant (tenant). Only orders with `customer_id` = that customer and `user_id` = that tenant count.
2. Ignore order names that are placeholder or junk (Unknown, Guest, Customer …, blank, and a trailing " None").
3. If the customer is a **shared number** (their orders carry **more than N distinct real names**), use the **most frequent** name, ties broken by most recent.
4. Otherwise, use the **most recent** order's name.
5. Only placeholder names are ever overwritten.

**Shared-number definition: RULED 2026-11-02 (owner).** A customer counts as a shared number when **their orders carry more than N different real names** (after junk is filtered out). Phone type plays no part: landlines and placeholder phones are not automatically shared.
- More than N distinct names → **most frequent** name (ties broken by most recent).
- N or fewer distinct names → **most recent** order's name.
- Planning will propose the value of **N** to the owner (agent suggestion: N = 2, so 3 or more distinct names = shared) using the name-count distribution. N must be a single config constant in the backfill script.
- Today's data: among the 2,901 recoverable customers, only 1 has more than one distinct name. N barely affects the current backfill. It matters mostly for shared numbers that are already real-named (the forward fix replaces placeholders only).

## INTAKE GATE: CLOSED (2026-11-02). Next: Planning (Impact Analysis + Implementation Plan).
