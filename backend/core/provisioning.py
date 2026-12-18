"""CR-118: Zero-touch restaurant provisioning — core logic.

Provision a CRM tenant for a POS restaurant. Idempotent: calling with
an existing (pos_id, restaurant_id) returns the existing doc unchanged.
"""
import logging
import os
from datetime import datetime, timezone
from typing import Tuple

from core.auth import generate_api_key  # CR-118: reuse existing key generator
from core.loyalty import default_loyalty_settings  # CR-118: same defaults as login path
from core.database import db

logger = logging.getLogger(__name__)


async def provision_tenant(
    restaurant_id: str,
    restaurant_name: str,
    email: str,
    pos_id: str = "0001",
    pos_name: str = "MyGenie",
    phone: str = "",
    provisioned_by: str = "pos",
) -> Tuple[dict, bool]:
    """Create or return existing CRM tenant.

    Returns (user_doc, created). ``created=True`` means a new doc was inserted;
    ``False`` means the tenant already existed (idempotent).
    """
    # CR-118: canonical user_id format
    user_id = f"pos_{pos_id}_restaurant_{restaurant_id}"

    # CR-118: check if already exists
    existing = await db.users.find_one(
        {"pos_id": pos_id, "restaurant_id": restaurant_id}, {"_id": 0}
    )
    if existing:
        return (existing, False)

    # CR-118: build new tenant doc
    now = datetime.now(timezone.utc).isoformat()
    api_key = generate_api_key()
    user_doc = {
        "id": user_id,
        "pos_id": pos_id,
        "pos_name": pos_name,
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant_name,
        "email": email,
        "phone": phone,
        "api_key": api_key,
        "crm_token_registered_with_pos": True,  # CR-118: POS already knows the key
        "provisioned_by": provisioned_by,  # CR-118: "pos" | "login_fallback" | "pos_bulk"
        "provisioned_at": now,
        "created_at": now,
        "last_login": None,
    }

    try:
        await db.users.insert_one(user_doc)
    except Exception as e:
        # CR-118: DuplicateKeyError (race condition) — re-read and return
        if "duplicate key" in str(e).lower() or "DuplicateKeyError" in str(type(e).__name__):
            logger.info(f"CR-118 provision race: {user_id} already exists, returning existing")
            existing = await db.users.find_one(
                {"pos_id": pos_id, "restaurant_id": restaurant_id}, {"_id": 0}
            )
            return (existing, False)
        raise

    # CR-118: create default loyalty settings (all OFF, same as login path)
    existing_ls = await db.loyalty_settings.find_one({"user_id": user_id})
    if not existing_ls:
        settings_doc = default_loyalty_settings(user_id)
        try:
            await db.loyalty_settings.insert_one(settings_doc)
        except Exception:
            pass  # CR-118: idempotent — settings may already exist from a parallel call

    logger.info(f"CR-118 provisioned: user_id={user_id} by={provisioned_by} restaurant={restaurant_name}")
    return (user_doc, True)
