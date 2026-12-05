"""CR-126 QA — ad-hoc live checks on fake outlet (auto-cleanup). Run: python tests/manual/cr126_qa_verify.py"""
import asyncio, os, sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from core.database import db
import routers.pos as pos
import routers.customers as crm
import routers.scan as scan
import routers.campaigns as camp
from models.schemas import CustomerCreate, CustomerUpdate

UID = "cr126_qa_outlet"
USER = {"id": UID, "email": "cr126qa@test.local", "restaurant_name": "CR126 QA"}
res = []
def chk(name, cond, info=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name, info)

async def get(phone):
    return await db.customers.find_one({"user_id": UID, "phone": phone}, {"_id": 0})

async def main():
    req = MagicMock(); req.headers = {}; req.client = MagicMock(host="127.0.0.1")
    try:
        # QA-1 POS update W4: mobile -> landline -> mobile
        await pos.pos_create_customer(pos.POSCustomerCreate(pos_id="mygenie", restaurant_id="t", name="QA Upd", phone="9876501261"), user=USER)
        c = await get("9876501261")
        await pos.pos_update_customer(c["id"], pos.POSCustomerUpdate(phone="01772600001"), user=USER)
        c2 = await db.customers.find_one({"id": c["id"]}, {"_id": 0})
        chk("QA-1a POS update mobile->landline", c2["phone"] == "1772600001" and c2.get("phone_type") == "landline" and c2.get("phone_invalid") is False, (c2["phone"], c2.get("phone_type")))
        await pos.pos_update_customer(c["id"], pos.POSCustomerUpdate(phone="9876501262"), user=USER)
        c3 = await db.customers.find_one({"id": c["id"]}, {"_id": 0})
        chk("QA-1b POS update landline->mobile", c3.get("phone_type") == "mobile", c3["phone"])
        # QA-2 POS update with invalid: still flagged, not blocked
        await pos.pos_update_customer(c["id"], pos.POSCustomerUpdate(phone="12345"), user=USER)
        c4 = await db.customers.find_one({"id": c["id"]}, {"_id": 0})
        chk("QA-2 POS update invalid still flagged phone_invalid", c4.get("phone_invalid") is True)

        # QA-3 POS create with invalid number still stored + flagged (CR-085 regression)
        await pos.pos_create_customer(pos.POSCustomerCreate(pos_id="mygenie", restaurant_id="t", name="QA Bad", phone="985750000"), user=USER)
        b = await get("985750000")
        chk("QA-3 POS create invalid -> phone_invalid True", b and b.get("phone_invalid") is True)

        # QA-4 POS lookup finds landline (W5 read path)
        await pos.pos_create_customer(pos.POSCustomerCreate(pos_id="mygenie", restaurant_id="t", name="QA Land", phone="01772600002"), user=USER)
        r = await pos.pos_customer_lookup(pos.POSCustomerLookup(phone="01772600002"), user=USER)
        chk("QA-4 POS lookup with 0-prefixed landline finds customer", r.success, r.message)
        r = await pos.pos_customer_lookup(pos.POSCustomerLookup(phone="1772600002"), user=USER)
        chk("QA-4b POS lookup without 0 finds same customer", r.success)

        # QA-5 POS order with same landline links to existing (no duplicate)
        od = SimpleNamespace(user_id=None, cust_mobile="01772600002", cust_name="QA Land", cust_email=None, pos_id="mygenie", restaurant_id="t")
        cust, is_new, _ = await pos._find_or_create_customer(od, USER, {}, "2026-01-01T00:00:00+00:00")
        chk("QA-5 POS order with existing landline links (is_new False)", cust and not is_new)
        # QA-5b placeholder number accepted + linked (owner decision)
        od2 = SimpleNamespace(user_id=None, cust_mobile="1000000001", cust_name="QA Placeholder", cust_email=None, pos_id="mygenie", restaurant_id="t")
        cp, new1, _ = await pos._find_or_create_customer(od2, USER, {}, "2026-01-01T00:00:00+00:00")
        cp2, new2, _ = await pos._find_or_create_customer(od2, USER, {}, "2026-01-01T00:00:00+00:00")
        chk("QA-5b placeholder 1000000001 created then linked", cp and new1 and cp2 and not new2 and cp["id"] == cp2["id"] and cp.get("phone_type") == "landline")
        # QA-5c blank phone still guest
        od3 = SimpleNamespace(user_id=None, cust_mobile="", cust_name="", cust_email=None, pos_id="mygenie", restaurant_id="t")
        g, _, _ = await pos._find_or_create_customer(od3, USER, {}, "2026-01-01T00:00:00+00:00")
        chk("QA-5c blank phone -> guest", g is None)

        # QA-6 CRM update W10 mobile -> landline
        await crm.create_customer(CustomerCreate(name="QA CRM", phone="9876501263"), req, user=USER)
        cc_ = await get("9876501263")
        await crm.update_customer(cc_["id"], CustomerUpdate(phone="02226500003"), req, user=USER)
        cc2 = await db.customers.find_one({"id": cc_["id"]}, {"_id": 0})
        chk("QA-6 CRM update -> landline", cc2.get("phone_type") == "landline" and cc2["phone"] == "2226500003")
        try:
            await crm.update_customer(cc_["id"], CustomerUpdate(phone="1111111111"), req, user=USER)
            chk("QA-6b CRM update all-same rejected", False)
        except Exception as e:
            chk("QA-6b CRM update all-same rejected", getattr(e, "status_code", None) == 422)

        # QA-7 CRM create international stays mobile
        await crm.create_customer(CustomerCreate(name="QA UK", phone="7911100126", country_code="+44"), req, user=USER)
        uk = await db.customers.find_one({"user_id": UID, "name": "QA UK"}, {"_id": 0})
        chk("QA-7 +44 create -> mobile, cc +44", uk and uk.get("phone_type") == "mobile" and uk["country_code"] == "+44")

        # QA-8 CSV classifier W11
        row = crm._validate_and_classify_row({"name": "QA CSV", "phone": "01124500004"}, set())
        rowm = crm._validate_and_classify_row({"name": "QA CSV2", "phone": "9876501264"}, set())
        rowb = crm._validate_and_classify_row({"name": "QA CSV3", "phone": "1111111111"}, set())
        chk("QA-8 CSV classifier landline/mobile/invalid", row.get("phone_type") == "landline" and rowm.get("phone_type") == "mobile" and rowb["status"] == "error", (row.get("phone_type"), rowm.get("phone_type"), rowb["status"]))

        # QA-9 QR skip-otp W13
        with patch.object(scan, "_resolve_restaurant_id", AsyncMock(return_value=UID)), \
             patch.object(scan, "_lookup_rate_limited", AsyncMock(return_value=None)):
            try:
                await scan.skip_otp_login(scan.SkipOTPRequest(phone="01772600005", restaurant_id=UID, name="QA QR"), req)
            except Exception as e:
                print("   skip-otp raised (post-insert ok?):", repr(e)[:120])
        q = await get("1772600005")
        chk("QA-9 skip-otp landline -> phone_type landline", q and q.get("phone_type") == "landline")

        # QA-10 Campaign send V16: 1 landline + 1 opted-out + 1 mobile
        aud = [
            {"id": "a1", "name": "L", "phone": "1772600006", "country_code": "+91", "phone_type": "landline"},
            {"id": "a2", "name": "O", "phone": "9876501265", "country_code": "+91", "whatsapp_opt_in": False},
            {"id": "a3", "name": "M", "phone": "9876501266", "country_code": "+91", "phone_type": "mobile"},
            {"id": "a4", "name": "Legacy", "phone": "9876501267", "country_code": "+91"},
        ]
        cid = "cr126_qa_campaign"
        await db.campaigns.insert_one({"id": cid, "user_id": UID, "name": "CR126 QA", "audience_id": "x", "template_id": "1", "variable_mappings": {}, "status": "running"})
        bulk = AsyncMock(return_value={"results": [], "total": 0})
        with patch.object(camp, "get_user_authkey", AsyncMock(return_value="k")), \
             patch.object(camp, "_resolve_audience_customers", AsyncMock(return_value=aud)), \
             patch.object(camp, "_get_template_send_media", AsyncMock(return_value=(None, None, None))), \
             patch.object(camp, "send_bulk_messages", bulk):
            await camp._execute_campaign_send(cid, UID)
        run = await db.campaign_runs.find_one({"campaign_id": cid}, {"_id": 0})
        sent_phones = [m.phone for m in bulk.call_args.args[1]] if bulk.called else []
        chk("QA-10 campaign run counts", run and run.get("landline_excluded") == 1 and run.get("opted_out_skipped") == 1 and run.get("target_count") == 2 and run.get("audience_count") == 4,
            run and {k: run.get(k) for k in ("audience_count", "opted_out_skipped", "landline_excluded", "target_count")})
        chk("QA-10b landline not in bulk send; mobile+legacy are", "1772600006" not in sent_phones and set(sent_phones) == {"9876501266", "9876501267"}, sent_phones)
    finally:
        out = {}
        for col in ("customers", "campaigns", "campaign_runs", "whatsapp_message_logs", "points_transactions"):
            out[col] = (await db[col].delete_many({"user_id": UID})).deleted_count
        left = sum([await db[c].count_documents({"user_id": UID}) for c in out])
        print("cleanup:", out, "remaining:", left)
    p = sum(1 for _, ok in res if ok)
    print(f"RESULT {p}/{len(res)}")

asyncio.run(main())
