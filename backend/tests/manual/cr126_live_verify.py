import asyncio, os, sys, logging
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from core.database import db
from routers.pos import pos_create_customer, POSCustomerCreate, _find_or_create_customer
from routers.customers import create_customer
from models.schemas import CustomerCreate
import core.whatsapp as wa

UID = "cr126_test_outlet"
USER = {"id": UID, "email": "cr126@test.local", "restaurant_name": "CR126 TEST"}
res = []
def chk(name, cond, info=""):
    res.append(cond); print(("PASS " if cond else "FAIL ") + name, info)

async def main():
    try:
        # V11 POS create landline
        await pos_create_customer(POSCustomerCreate(pos_id="mygenie", restaurant_id="t", name="CR126 Land", phone="01772654157"), user=USER)
        d = await db.customers.find_one({"user_id": UID, "phone": "1772654157"}, {"_id": 0})
        chk("V11 POS create landline", d and d.get("phone_type") == "landline", d and (d["phone"], d.get("phone_type"), d.get("phone_raw")))
        # POS create mobile
        await pos_create_customer(POSCustomerCreate(pos_id="mygenie", restaurant_id="t", name="CR126 Mob", phone="9876500126"), user=USER)
        d = await db.customers.find_one({"user_id": UID, "phone": "9876500126"}, {"_id": 0})
        chk("V11b POS create mobile", d and d.get("phone_type") == "mobile")
        # V12 POS order auto-create with landline cust_mobile
        from types import SimpleNamespace
        od = SimpleNamespace(user_id=None, cust_mobile="01124567890", cust_name="CR126 Order", cust_email=None, pos_id="mygenie", restaurant_id="t")
        try:
            cust, is_new, _ = await _find_or_create_customer(od, USER, {}, "2026-01-01T00:00:00+00:00")
            chk("V12 POS order landline create", cust and is_new and cust.get("phone_type") == "landline", cust and cust.get("phone"))
        except Exception as e:
            chk("V12 POS order landline create", False, repr(e))
        # V13/V14 CRM create
        req = MagicMock(); req.headers = {}; req.client = MagicMock(host="127.0.0.1")
        for ph, exp, tag in (("02226543210", "landline", "V13"), ("9876500127", "mobile", "V14")):
            try:
                await create_customer(CustomerCreate(name=f"CR126 {tag}", phone=ph), req, user=USER)
                d = await db.customers.find_one({"user_id": UID, "name": f"CR126 {tag}"}, {"_id": 0})
                chk(f"{tag} CRM create {exp}", d and d.get("phone_type") == exp, d and d["phone"])
            except Exception as e:
                chk(f"{tag} CRM create {exp}", False, repr(e))
        # Invalid still rejected on CRM path
        try:
            await create_customer(CustomerCreate(name="CR126 bad", phone="1111111111"), req, user=USER)
            chk("V9 all-same rejected on CRM", False)
        except Exception as e:
            chk("V9 all-same rejected on CRM", "valid" in str(getattr(e, "detail", e)).lower())
        # V15 WhatsApp skip
        fdb = MagicMock(); fdb.users.find_one = AsyncMock(return_value={"authkey_api_key": "k", "restaurant_name": "x"})
        fdb.custom_templates.find_one = AsyncMock(return_value=None)
        fdb.whatsapp_message_logs.insert_one = AsyncMock()
        fdb.coupons.find_one = AsyncMock(return_value=None)
        cfg = {"template_id": "1", "variable_mappings": {}, "is_enabled": True}
        with patch.object(wa, "get_event_template_config", AsyncMock(return_value=cfg)), \
             patch.object(wa, "send_single_message", AsyncMock(return_value="SENT")) as snd:
            r = await wa.trigger_whatsapp_event(fdb, UID, "points_earned", {"id": "L", "phone": "1772654157", "country_code": "+91", "phone_type": "landline"}, {})
            chk("V15 landline skipped", r is None and not snd.called)
            snd.reset_mock()
            await wa.trigger_whatsapp_event(fdb, UID, "points_earned", {"id": "M", "phone": "9876500126", "country_code": "+91", "phone_type": "mobile"}, {})
            chk("V15b mobile not skipped by gate", snd.called)
            snd.reset_mock()
            await wa.trigger_whatsapp_event(fdb, UID, "points_earned", {"id": "N", "phone": "9876500128", "country_code": "+91"}, {})
            chk("V15c legacy (no phone_type) not skipped", snd.called)
    finally:
        r = await db.customers.delete_many({"user_id": UID})
        r2 = await db.points_transactions.delete_many({"user_id": UID})
        left = await db.customers.count_documents({"user_id": UID})
        print(f"cleanup: deleted {r.deleted_count} customers, {r2.deleted_count} txns, remaining={left}")
    print(f"RESULT {sum(res)}/{len(res)}")

logging.basicConfig(level=logging.WARNING)
asyncio.run(main())
