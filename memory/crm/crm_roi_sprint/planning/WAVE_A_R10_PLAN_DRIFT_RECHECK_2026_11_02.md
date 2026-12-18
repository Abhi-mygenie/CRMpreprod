# Wave A — R10 Plan-Drift Recheck (pre-Wave-A, after CR-124 / BUG-038 / CR-126)
**Date**: 2026-11-02 · **Role**: Planning (read-only recheck) · **Source**: handover `handoff/SESSION_2026_11_02_HANDOVER_CR126_AND_PRE_WAVE_A_RECHECK.md` §3 R10
**Compared**: `CR_111_IMPACT_ANALYSIS.md`, `CR_113_CR_114_IMPACT_ANALYSIS.md`, `CR_115_IMPACT_ANALYSIS.md`, `CR_110_AMEND_BUG_035_IMPACT_ANALYSIS.md`, `WAVE_A_SEQUENCE_AND_CONFLICTS_2026_10_10.md` (all dated 2026-10-10) against the current code.
**No code changed. No data written.**

## 1. Summary
| Group | Result | Headline |
|---|---|---|
| G1 CR-111 + BUG-036 | **MAJOR DRIFT** | CR-124 already moved the importer to `normalize_phone` with a cc-aware dedup, a `phone_match` update key and an optional `country_code` column. **CR-111 is mostly done already.** The IA's Q1 ruling ("+91 only") is now contradicted by the shipped CR-124 Q6=a. |
| G2 CR-113/114 + BUG-028/038/039 | **DRIFT (scope)** | BUG-038 is **already fixed** (`customers.py:473,476`). Realtime `pos_customer_id` is **already written** in code (`pos.py:928`). CR-126 changes what "invalid phone" means. CR-114 needs the new metrics. Line numbers are only slightly shifted. |
| G3 CR-115 + BUG-037 | **LINE DRIFT only** | The design is still valid. Anchors moved by +2 to +5 lines in `customers.py`. The `migration.py` anchors are unchanged. |
| G4 CR-110 amend + BUG-035/040 | **BLOCKER** | **`scripts/push_and_refresh_tokens.py` does not exist in this repo** (no `/app/scripts` and no `/app/backend/scripts`; there is no git history for it). |

## 2. Detail by group

### G1 — CR-111 (importer)
| IA said (2026-10-10) | Code now | Drift |
|---|---|---|
| `_validate_and_classify_row` uses its own 10-digit rule; `normalize_phone` is not called (`:111-117`) | `customers.py:112-116` calls `normalize_phone(phone, row_cc)` (CR-124) and rejects `invalid` | **Already done** |
| `existing_phones` keyed on the raw phone | `:1550` keyed `"{cc}:{phone}"` (cc-aware) | **Already done** |
| `UpdateOne({"phone": ...})` phone-only key | `:1657-1658` `phone_match(user, phone, cc)` | **Already done** |
| `country_code` hard-coded `+91` (`:1631`) | `:1638` uses the row's `country_code`, defaulting to +91 | **Already done**. This contradicts the IA Q1 ruling (+91 only); CR-124 Q6=a shipped an optional cc column |
| Junk such as `1234567890` rejected | After CR-126, `1234567890` is **accepted as a landline** (owner decision) | IA V4 expectation is **obsolete** |
| — | `phone_type` is stored (CR-126 W11, `:138`) | new |

**Remaining CR-111 delta**: verify only. Check the IA V1–V5 cases against the current code with V4 updated; most likely tests only. **Proposal**: re-scope CR-111 to "verify + tests" or close it as delivered by CR-124. **Owner decision needed (R10-Q1).**

### G2 — CR-113 / CR-114 (+ BUG-028/038/039)
| Item | IA anchor | Now | Drift / note |
|---|---|---|---|
| (a) order_sync link status | `migration.py:209-224` | `:209, :219, :224` | none |
| (a) `migration_sync_logs` progress | `:523-530`, `:544-550` | `:523`, `:544`, `:560` | none |
| (a) `get_migration_status` | `:570-645` | `:571`, breakdown `:642` | +1 |
| (a) scope-add: persist realtime `pos_customer_id` | "not stored", `pos.py:~1740` | **`pos.py:928` already writes `"pos_customer_id": order_data.user_id`** in `_save_order_and_transactions` | **Likely already done.** Verify on real realtime orders at Impl Plan (no realtime-tagged orders found in preprod to confirm) |
| (a) `unlinked_invalid_phone` | based on `normalize_phone` status | CR-126 makes 10-digit 1–5 numbers **valid landlines** | Fewer orders classed as invalid. Vocabulary is still fine; IA V1 fixtures must use a CR-126-invalid phone (e.g. `1111111111`) |
| (b) customer_sync counters | `customers.py:371-379`, `:457-473` | normalize `:381-382`, dedup `:464-476` | +3 to +5 |
| (b) **BUG-038** fold-in | fix `phone_match` → `phone_match_doc` | **Already fixed** (`:473`, `:476`, BUG-038 markers) | **Remove from G2 scope**; keep IA V4 as a regression test |
| (c) W2 guest trace | `pos.py:1798-1819` | `webhook/payment-received` `:1843`; guest branch `~:1853-1875` | **+~55 lines** |
| Realtime `guest_order/guest_reason` | `pos.py:1746-1747` | `:1793-1794` | +47 |
| (d) `Customer` schema | `schemas.py:447`, no `phone_invalid` | `:447`; `phone_type` added `:472`; **still no `phone_invalid` / `phone_raw`** | Still needed. Add the 2 fields next to `phone_type` |
| (d) `list_customers` | `customers.py:1087` | `:1092` | +5 |
| (d)/BUG-028 `CustomersPage.jsx` | `:785`, `:916`, `:1591` | `:785`, `:917` | +1 |
| `MigrationPage.jsx` | `:95` | `:95-96` | none |
| `server.py` indexes | startup block | `:28-39` | none |
| **CR-114 metrics** | 12 metrics | — | **Add**: `landline_count` (CR-126 IA §7) and `placeholder_name_count` (CR-127 (d)). `invalid_unflagged` must use the CR-126 normalizer (landlines are not invalid) |
| **CR-127 (a) forward fix** | not in IA | Owner Q2: inside G2 | **Add** to the G2 plan: `migration.py` order loop `~:192/:231` and the order→customer stats block (name update only when the name is a placeholder; strip the `" None"` junk) |

### G3 — CR-115 (+ BUG-037)
| Item | IA anchor | Now | Drift |
|---|---|---|---|
| order_sync 401 | `migration.py:154-166` | `:154` | none |
| order_sync loop head | `:139` | `:139` | none |
| `background_order_sync` | — | `:44` | — |
| guard (→409) | `:828-833` | `:828-833` (message `:832`) | none |
| sync-orders endpoint | `:799-842` | `:799-800`, token header `:817` | none |
| customer_sync 401 | `customers.py:308-320` | `:310-314` | +2 |
| customer insert (re-link collect) | `:528-530` | `:531` | +3 |
| `last_customer_sync_at` set | `:587-590` | `:592` | +5 |
| sync-mygenie endpoint | `:734-770` | `:737`, header `:754` | +3 |
| `auth.py` `$set` | `:365-371` | `:364-370` | −1 |
| `get_me` | `:114-140` | `:115` | +1 |
| `UserResponse` | `schemas.py:195-230` | `:195`, `mygenie_token :228` | none |
| (d) re-link excludes placeholder pids (BUG-039) | — | unchanged | none |

The design is still valid. CR-126 has no effect on G3 (re-link is by pid only).

### G4 — CR-110 amend (+ BUG-035/040)
- **The target script `scripts/push_and_refresh_tokens.py` is missing.** The fresh clone of `main` has no `scripts/` directory at all. The IA describes an 87-line script that no longer exists in this repo.
- **Owner decision needed (R10-Q2)**: is the script kept elsewhere (another repo or server), was it removed on purpose, or should G4 rebuild it from the IA §2 design? Until answered, **G4 is blocked**. BUG-035's "do not run as-is" risk is moot in this repo.

## 3. Cross-group updates for `WAVE_A_SEQUENCE_AND_CONFLICTS`
| Change | Effect |
|---|---|
| G1 mostly delivered by CR-124 | G1 shrinks to verification. The parallel G1 ∥ G2 track becomes trivial |
| G2 −BUG-038 (done), −realtime pid (likely done), +CR-127(a), +2 CR-114 metrics | Net effort is about the same |
| `migration.py` order loop now has 3 writers (CR-113a, CR-127a, CR-115) | Order: CR-113a → CR-127a (same session) → CR-115 |
| G4 blocked on the missing script | Wave A exit can proceed without G4 if the owner agrees |

## 4. Owner questions raised by R10
| # | Question | Recommendation |
|---|---|---|
| **R10-Q1** | CR-111: close as delivered by CR-124 (with a verification test pass), or keep it open? | Close after a verification pass (V1–V5 with V4 updated for CR-126) |
| **R10-Q2** | `push_and_refresh_tokens.py` is missing. Where is it, and should G4 rebuild it? | Locate it first. If it's gone, rebuild from the IA §2 design (dry-run default, `getpass`, no hard-coded password) or drop G4 from Wave A |
| **R10-Q3** | Realtime `pos_customer_id` appears already written (`pos.py:928`). Drop the G2 scope-add? | Drop it, keep a test asserting it |

```
R10 complete: Wave A plan-drift recheck
G1: MAJOR DRIFT (mostly delivered by CR-124) · G2: scope drift (BUG-038 done, realtime pid likely done, +CR-127a, +CR-114 metrics) · G3: line drift only · G4: BLOCKED (script missing)
Docs: planning/WAVE_A_R10_PLAN_DRIFT_RECHECK_2026_11_02.md
Next: owner answers R10-Q1..Q3 → Implementation Plan for Group 2
```

> 2026-11-02 update: R8 closed. The owner keeps the 7 CAFE 103 QA test customers. The CR-114 snapshot and CR-116 report must treat them as known QA records.
