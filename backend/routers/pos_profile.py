"""CR-129: POS → CRM profile / bill-settings receiver + export."""
import logging
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Header, Query
from pydantic import TypeAdapter, EmailStr, ValidationError

from core.database import db
from routers.auth import _PROFILE_VALIDATORS, _BILL_SETTINGS_KEYS  # CR-129: reuse
from routers.pos_provision import _verify_provision_secret  # CR-129: same secret as CR-118

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pos/restaurants", tags=["POS Profile"])  # CR-129

_TOP_FIELDS = {  # CR-129: R-4
    "restaurant_name", "email", "phone", "gstin", "legal_name", "state",
    "address_line1", "address_line2", "city", "pincode", "fssai_license",
    "pan", "vat_number", "pos_name",
    "einvoice_link", "instagram_link", "google_review_link", "feedback_link",
}
_IDENTITY_FIELDS = {"pos_id", "restaurant_id"}  # CR-129: R-3 never updatable
_BS_BOOL = {"show_gstin", "show_fssai", "show_sac_code", "show_customer_gstin",
            "show_amount_in_words", "show_veg_dots", "show_loyalty_section"}
_UPPER = {"gstin", "pan"}
_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DATE_FORMATS = {"DD MMM YYYY", "DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"}  # CR-129: Q5
_EMAIL = TypeAdapter(EmailStr)
_BS_DEFAULTS = {  # CR-129: R-8 (invoice_prefix intentionally absent)
    "date_format": "DD MMM YYYY", "currency_symbol": "₹",
    "header_color": "#2B2B2B", "accent_color": "#F26B33",
    **{k: True for k in _BS_BOOL},
}
_EXPORT_PROJECTION = {"_id": 0, "pos_id": 1, "restaurant_id": 1,
                      **{f: 1 for f in _TOP_FIELDS}, "bill_settings": 1}  # CR-129: R-10


def _bad(rid, field, message):
    logger.warning("CR-129 pos_profile rejected rid=%s field=%s", rid, field)  # CR-129: never log value
    raise HTTPException(status_code=400, detail={"message": message, "field": field})


def _is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _clean(rid, key, v, field):
    """CR-129: normalise + validate one value; raises 400 on bad input."""
    if key in _BS_BOOL:
        if not isinstance(v, bool):
            _bad(rid, field, f"{key} must be true or false")
        return v
    if not isinstance(v, str):
        _bad(rid, field, f"{key} must be a string")
    v = v.strip()
    if key in _UPPER:
        v = v.upper()
    if key in _PROFILE_VALIDATORS:
        regex, msg = _PROFILE_VALIDATORS[key]
        if not regex.match(v):
            _bad(rid, field, msg)
    if key == "email":
        try:
            _EMAIL.validate_python(v)
        except ValidationError:
            _bad(rid, field, "Invalid email")
    if key in ("header_color", "accent_color") and not _COLOR_RE.match(v):
        _bad(rid, field, f"{key} must be #RRGGBB")
    if key == "date_format" and v not in _DATE_FORMATS:
        _bad(rid, field, f"date_format must be one of {sorted(_DATE_FORMATS)}")
    if key == "bill_logo_url" and not v.startswith("https://"):
        _bad(rid, field, "bill_logo_url must start with https://")
    return v


def _apply_defaults(user, set_dict):
    """CR-129: R-8 smart defaults — only fill keys blank in DB and not in this push."""
    existing_bs = user.get("bill_settings") or {}
    for k, d in _BS_DEFAULTS.items():
        if _is_blank(existing_bs.get(k)) and f"bill_settings.{k}" not in set_dict:
            set_dict[f"bill_settings.{k}"] = d
    phone = set_dict.get("phone") or user.get("phone")
    if phone and _is_blank(existing_bs.get("footer_contact")) and "bill_settings.footer_contact" not in set_dict:
        set_dict["bill_settings.footer_contact"] = phone


async def _find_user(restaurant_id, pos_id, projection):
    user = await db.users.find_one({"pos_id": pos_id, "restaurant_id": restaurant_id}, projection)
    if not user:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return user


def _export_doc(u):
    bs = u.get("bill_settings") or {}
    return {**{k: u.get(k, "") for k in ("pos_id", "restaurant_id", *sorted(_TOP_FIELDS))},
            "bill_settings": {k: bs[k] for k in sorted(_BILL_SETTINGS_KEYS) if k in bs}}


@router.get("/export")  # CR-129: bulk export (Q6) — static path
async def export_all(
    pos_id: str = Query("0001"),
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    docs = await db.users.find({"pos_id": pos_id}, _EXPORT_PROJECTION).to_list(None)
    return {"count": len(docs), "restaurants": [_export_doc(u) for u in docs]}


@router.get("/{restaurant_id}/export")  # CR-129: single export
async def export_one(
    restaurant_id: str,
    pos_id: str = Query("0001"),
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    return _export_doc(await _find_user(restaurant_id, pos_id, _EXPORT_PROJECTION))


@router.put("/{restaurant_id}")  # CR-129: A2 receiver
async def update_restaurant_profile(
    restaurant_id: str,
    body: dict,
    pos_id: str = Query("0001"),  # CR-129: P-1
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    user = await _find_user(restaurant_id, pos_id, {"_id": 0, "id": 1, "phone": 1, "bill_settings": 1})

    set_dict, ignored = {}, []
    for k, v in body.items():
        if k == "bill_settings":
            if _is_blank(v):
                continue
            if not isinstance(v, dict):
                _bad(restaurant_id, "bill_settings", "bill_settings must be an object")
            for bk, bv in v.items():
                if bk not in _BILL_SETTINGS_KEYS:
                    ignored.append(f"bill_settings.{bk}")
                elif not _is_blank(bv):
                    set_dict[f"bill_settings.{bk}"] = _clean(restaurant_id, bk, bv, f"bill_settings.{bk}")
        elif k in _IDENTITY_FIELDS or k not in _TOP_FIELDS:
            ignored.append(k)
        elif not _is_blank(v):
            set_dict[k] = _clean(restaurant_id, k, v, k)

    if not set_dict:
        return {"updated": False, "user_id": user["id"], "updated_fields": [], "ignored_fields": ignored}

    _apply_defaults(user, set_dict)
    updated_fields = sorted(set_dict)
    set_dict["profile_updated_by"] = "pos"  # CR-129: R-9 audit
    set_dict["profile_updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.users.update_one({"id": user["id"]}, {"$set": set_dict})
    logger.info("CR-129 pos_profile updated rid=%s fields=%d", restaurant_id, len(updated_fields))
    return {"updated": True, "user_id": user["id"], "updated_fields": updated_fields, "ignored_fields": ignored}
