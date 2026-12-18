"""CR-128 — Ops script: set invoice_whatsapp_enabled per restaurant.

Usage:
    python migrations/cr128_set_invoice_whatsapp.py --restaurant-id 672 --on
    python migrations/cr128_set_invoice_whatsapp.py --restaurant-id 672 --off

Safe to run multiple times (idempotent). DB write — requires owner approval per run.
"""
import argparse
import asyncio
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")


async def run(restaurant_id: str, enabled: bool):
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = client[os.environ["DB_NAME"]]

    result = await db.users.update_one(
        {"restaurant_id": restaurant_id},
        {"$set": {"invoice_whatsapp_enabled": enabled}},
    )
    print(f"CR-128 set_invoice_whatsapp: restaurant_id={restaurant_id} enabled={enabled}")
    print(f"  matched={result.matched_count} modified={result.modified_count}")
    if result.matched_count == 0:
        print(f"  WARNING: no user doc found with restaurant_id={restaurant_id}")
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CR-128: Set invoice WhatsApp toggle per restaurant")
    parser.add_argument("--restaurant-id", required=True, help="Restaurant ID (e.g. 672)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--on", action="store_true", help="Enable invoice WhatsApp")
    group.add_argument("--off", action="store_true", help="Disable invoice WhatsApp")
    args = parser.parse_args()
    asyncio.run(run(args.restaurant_id, args.on))
