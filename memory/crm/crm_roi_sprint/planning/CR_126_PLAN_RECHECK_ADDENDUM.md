# CR-126 — Plan Recheck Addendum (code + live data probe)

**Role**: Planning · **Scope probed**: CAFE 103 (`pos_0001_restaurant_644`), The Palm House (`pos_0001_restaurant_541`), global landline-candidate scan · **No code changed.**

## 1. Data probe

| Metric | CAFE 103 | The Palm House |
|---|---|---|
| Customers | 346 | 313 |
| Current normalizer: ok / fixed / invalid | 309 / 24 / 13 | 168 / 33 / 112 |
| Under plan rule: mobile / landline / intl / invalid | 329 / 4 / 4 / 9 | 187 / 34 / 14 / 78 |
| "Landline" spend | ₹3.10L | ₹2.46L |
| Real Indian landlines among "landline" | 2 (Shimla 0177) | ~0 |
| Placeholder numbers among "landline" | 2 (1234567890, 1234567895) | ~17 (1000000001…, 1010101010, 1313131313, 1234567891, 1111111119) |
| Foreign mobiles typed without + code | 0 | ~8 (German 0171/0160/0177/0179, Canada 416/438, US 401) |
| Keypad patterns | 0 | 1478523690, 1478965230, 3265xxxxxx, 3698564123 |
| Duplicate groups after normalization | 15 | 9 |
| `phone_invalid` flagged | 0 | 0 |
| Unlinked orders | 10,812 (all no mobile) | 12,256 (10,830 no mobile; 141 landline-like ₹92k, mostly 3265… junk) |
| WhatsApp logs to landline-like numbers | 0 | 0 |

Global: 86 landline candidates over 15 tenants (restaurant_478 = 18, 675 = 6, 672 = 5, 699 = 5).

## 2. Gaps in the plan

| # | Severity | Gap | Fix |
|---|---|---|---|
| G1 | HIGH | CAFE 103 "Unknown" `01772654157` (218 visits, ₹1.46L) is stored non-canonical. After CR-126 a POS order normalizes to `1772654157`, `phone_match` misses, and a **duplicate customer is created**. It is the only such row globally. | Canonicalize this one row as part of CR-126 (phone → `1772654157`, `phone_raw` kept, `phone_type=landline`), or add a `phone_raw` fallback lookup. |
| G2 | HIGH | The `digits[0] in "12345"` rule accepts placeholders. Palm House would go from 112 invalid to 78, with about 17 junk numbers tagged "landline". The plan's test `1234567890 → ok` builds this in. | Add a junk guard to both mobile and landline: ≥6 of the same digit, ascending/descending runs, repeating 2/4/5-digit blocks. Keep `1234567890` **invalid**. |
| G3 | MED | Foreign mobiles typed without + code (Goa tourists) get labelled "landline". This label is wrong, but they could not get WhatsApp anyway because the stored code is wrong. | Accept the label for now and flag these rows for the DQ-1 CR-116 report. |
| G4 | HIGH | The WhatsApp gate reads the stored `phone_type`. Old landline rows have `None`, so they would still be sent to until Wave C. | Gate at send time: run `normalize_phone` and then `classify_phone_type` in the send function and the campaign filter. No backfill needed. |
| G5 | MED | The plan names `send_event_message`, which does not exist. The real gate is `trigger_whatsapp_event` (core/whatsapp.py:712, phone at :835). Confirmed that loyalty_jobs, feedback, points, wallet, pos, pos_loyalty, loyalty.py and points_earned all go through it. | Correct the name. |
| G6 | MED | Send paths that skip the gate: POS direct-send (pos.py:3373), POS webhook send (~3521), manual send (whatsapp.py:~1634), resend_messages (whatsapp.py:2344). | Return `LANDLINE_NOT_SUPPORTED` before `send_single_message`. Campaign test-send (typed phone) can stay as is. |
| G7 | LOW | campaigns.py:391 per-customer skip logging and :611 target count; analytics.py:213 "whatsapp_enabled" count would still include landlines. | Apply the same filter and add a skip log reason `landline`. |
| G8 | LOW | `classify_phone_type` returns "mobile" for invalid phones. | Store `phone_type` only when status ≠ invalid. |
| G9 | LOW (UX) | No UI change, so staff cannot see why WhatsApp is not sent. | Optional "Landline · no WhatsApp" chip on CustomerCard/Detail, plus `phone_type` in the POS lookup response. |

## 3. Found but out of scope (DQ-1)
- UK mobiles typed as `07763951845` lose the 0 and are wrongly saved as Indian mobile `7763951845` (Palm House). Goes to Wave C.
- `+97548055447` is misparsed as cc `+9754`. Goes to Wave C.
- Palm House has one blank-phone customer with 236 visits and ₹84.5k spend. Goes to CR-116.
- Duplicate groups (CAFE 103: 15, Palm House: 9). Goes to CR-117 / CR-112.

## 4. Revised effort
About 4h → about 5.5h (junk guard, send-time gate, 4 extra send paths, 1-row fix).

## 5. Owner answers (round 1)
- G1 duplicate split: **Leave it.** Accept the duplicate of CAFE 103 `01772654157` until DQ-1 Wave C (CR-085-B).
- G4 WhatsApp gate: **Skip only customers already tagged** (stored `phone_type == "landline"`). Old untagged landlines keep getting send attempts until Wave C. Today there are 0 WhatsApp logs to landline-like numbers on either outlet.
- G2 junk: owner asked whether placeholder records have orders. **Confirmed**: 25 placeholder customers (CAFE 103: 2, 2 orders, ₹525; Palm House: 23, 330 linked orders, ₹1.94L, e.g. MARK 3265894565 has 76 orders, DORY 66, YVONNE 1000000001 59). CR-126 does not change existing records either way. The choice only affects **new** POS orders with these numbers. Today they become guest orders (unlinked). Accepting them links new orders to the existing record again. Pending owner decision.
- Extras (G6/G7/G9): owner asked for an explanation. Pending.

## 6. Owner answers (round 2), final
- G2: **Link new POS orders with placeholder numbers to the existing customer.** No junk guard; the original rule `digits[0] in "12345"` stays. Test `1234567890 → ok` stays as planned. Placeholders get flagged in the DQ-1 CR-116 report.
- G6/G7/G9 extras: **None. Keep the original plan** (E1–E8 only).
- Only correction kept: **G5**. E6 targets `trigger_whatsapp_event` (core/whatsapp.py:712, phone check ~:835). `send_event_message` does not exist.
- Accepted risks: G1 (CAFE 103 duplicate until Wave C), G3 (foreign mobiles labelled landline), G4 (old untagged landlines still get send attempts), G6 (direct/manual/resend paths not gated), G7 (reachable counts include landlines).

**Plan status: APPROVED, ready for implementation (original E1–E8 with the E6 name fix).**
