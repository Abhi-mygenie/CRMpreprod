"""CR-118: POS restaurant provisioning endpoint.

POS calls POST /api/pos/restaurants/provision on restaurant create.
Authenticated via X-POS-Provision-Secret header (shared secret).
"""
import hmac
import logging
import os
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, EmailStr
from typing import Optional

from core.provisioning import provision_tenant  # CR-118

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pos/restaurants", tags=["POS Provisioning"])  # CR-118


# CR-118: Request / Response models
class ProvisionRequest(BaseModel):
    restaurant_id: str  # CR-118: required, non-empty
    restaurant_name: str  # CR-118: required, non-empty
    email: EmailStr  # CR-118: required, valid email
    pos_id: str = "0001"  # CR-118: default for MyGenie
    pos_name: str = "MyGenie"  # CR-118: default
    phone: str = ""  # CR-118: optional


class ProvisionResponse(BaseModel):
    user_id: str
    api_key: str
    created: bool


def _verify_provision_secret(
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    """CR-118: verify shared secret header. Never log the secret."""
    expected = os.environ.get("POS_PROVISION_SECRET", "")
    if not expected:
        raise HTTPException(status_code=500, detail="Provision secret not configured")
    if not x_pos_provision_secret or not hmac.compare_digest(x_pos_provision_secret, expected):
        raise HTTPException(status_code=401, detail="Invalid provision secret")


@router.post("/provision", response_model=ProvisionResponse)
async def provision_restaurant(
    req: ProvisionRequest,
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    """CR-118: Create or return existing CRM tenant for a POS restaurant."""
    # CR-118: validate secret
    _verify_provision_secret(x_pos_provision_secret)

    # CR-118: validate non-empty required fields
    if not req.restaurant_id.strip():
        raise HTTPException(status_code=422, detail="restaurant_id must not be empty")
    if not req.restaurant_name.strip():
        raise HTTPException(status_code=422, detail="restaurant_name must not be empty")

    user_doc, created = await provision_tenant(
        restaurant_id=req.restaurant_id.strip(),
        restaurant_name=req.restaurant_name.strip(),
        email=req.email,
        pos_id=req.pos_id.strip() or "0001",
        pos_name=req.pos_name.strip() or "MyGenie",
        phone=req.phone.strip(),
        provisioned_by="pos",
    )

    # CR-118: log provision (never log the api_key)
    logger.info(
        f"CR-118 provision: user_id={user_doc['id']} created={created} restaurant_id={req.restaurant_id}"
    )

    return ProvisionResponse(
        user_id=user_doc["id"],
        api_key=user_doc["api_key"],
        created=created,
    )
