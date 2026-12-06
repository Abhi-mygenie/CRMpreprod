"""CR-128 — Ops script: seed/update the platform-default invoice template mapping.

Usage:
    python migrations/cr128_set_platform_default_template.py \
        --wid 57067 \
        --name "invoice_notification" \
        --mapping "1=customer_name,2=restaurant_name,3=einvoice_link"

Creates or updates two Mongo documents:
  1. whatsapp_event_template_map  (user_id="__platform_default__", event_key="send_bill")
  2. whatsapp_template_variable_map (user_id="__platform_default__", template_id=<wid>)

Re-run to change template wid or mapping. DB write — requires owner approval per run.
"""
import argparse
import asyncio
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")

PLATFORM_DEFAULT_USER_ID = "__platform_default__"


def parse_mapping(mapping_str: str) -> dict:
    """Parse '1=customer_name,2=restaurant_name,3=einvoice_link' → {'{{1}}': 'customer_name', ...}"""
    result = {}
    for pair in mapping_str.split(","):
        pair = pair.strip()
        if "=" not in pair:
            continue
        idx, var = pair.split("=", 1)
        key = "{{" + idx.strip() + "}}"
        result[key] = var.strip()
    return result


async def run(wid: str, name: str, mapping_str: str):
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = client[os.environ["DB_NAME"]]

    template_id = str(wid)
    mappings = parse_mapping(mapping_str)

    # 1. Upsert event→template mapping
    evt_result = await db.whatsapp_event_template_map.update_one(
        {"user_id": PLATFORM_DEFAULT_USER_ID, "event_key": "send_bill"},
        {"$set": {
            "user_id": PLATFORM_DEFAULT_USER_ID,
            "event_key": "send_bill",
            "template_id": template_id,
            "template_name": name,
            "is_enabled": True,
        }},
        upsert=True,
    )
    print(f"CR-128 event_template_map: user_id={PLATFORM_DEFAULT_USER_ID} event=send_bill wid={template_id}")
    print(f"  matched={evt_result.matched_count} modified={evt_result.modified_count} upserted={evt_result.upserted_id is not None}")

    # 2. Upsert variable mapping
    var_result = await db.whatsapp_template_variable_map.update_one(
        {"user_id": PLATFORM_DEFAULT_USER_ID, "template_id": template_id},
        {"$set": {
            "user_id": PLATFORM_DEFAULT_USER_ID,
            "template_id": template_id,
            "mappings": mappings,
            "modes": {},
        }},
        upsert=True,
    )
    print(f"CR-128 variable_map: user_id={PLATFORM_DEFAULT_USER_ID} template_id={template_id}")
    print(f"  matched={var_result.matched_count} modified={var_result.modified_count} upserted={var_result.upserted_id is not None}")
    print(f"  mappings: {mappings}")

    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CR-128: Seed platform-default invoice template")
    parser.add_argument("--wid", required=True, help="AuthKey template WID (e.g. 57067)")
    parser.add_argument("--name", required=True, help="Template name (e.g. invoice_notification)")
    parser.add_argument("--mapping", required=True, help="Variable mapping: '1=customer_name,2=restaurant_name,3=einvoice_link'")
    args = parser.parse_args()
    asyncio.run(run(args.wid, args.name, args.mapping))
