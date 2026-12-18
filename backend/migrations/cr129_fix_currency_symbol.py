"""CR-129 — Ops script: replace bill_settings.currency_symbol "Rs." with "₹".

Usage:
    python migrations/cr129_fix_currency_symbol.py            # dry-run (default, read-only)
    python migrations/cr129_fix_currency_symbol.py --apply    # DB write — owner approval per run

Idempotent.
"""
import argparse
import asyncio
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")

_FILTER = {"bill_settings.currency_symbol": "Rs."}


async def run(apply: bool):
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = client[os.environ["DB_NAME"]]
    docs = await db.users.find(_FILTER, {"_id": 0, "restaurant_id": 1}).to_list(None)
    print(f"CR-129 fix_currency_symbol: {len(docs)} doc(s) with currency_symbol='Rs.'")
    for d in docs:
        print(f"  restaurant_id={d.get('restaurant_id')}")
    if apply:
        result = await db.users.update_many(_FILTER, {"$set": {"bill_settings.currency_symbol": "₹"}})
        print(f"  APPLIED matched={result.matched_count} modified={result.modified_count}")
    else:
        print("  dry-run — no changes written (use --apply)")
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CR-129: Rs. → ₹ currency fix")
    parser.add_argument("--apply", action="store_true", help="Write changes (default is dry-run)")
    args = parser.parse_args()
    asyncio.run(run(args.apply))
