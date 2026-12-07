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
_DATE_FORMATS = ["DD MMM YYYY", "DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"]  # CR-129: Q5
_EMAIL = TypeAdapter(EmailStr)
_BS_DEFAULTS = {  # CR-129: R-8 (invoice_prefix intentionally absent)
    "date_format": "DD MMM YYYY", "currency_symbol": "₹",
    "header_color": "#2B2B2B", "accent_color": "#F26B33",
    **{k: True for k in _BS_BOOL},
}
_AUDIT_FIELDS = {"profile_updated_by", "profile_updated_at"}


def _bad(rid, field, message):
    # CR-129: never log the value
    logger.warning("CR-129 pos_profile rejected rid=%s field=%s", rid, field)
    raise HTTPException(status_code=400, detail={"message": message, "field": field})


def _is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _clean(rid, key, v):
    if key in _BS_BOOL:
        if not isinstance(v, bool):
            _bad(rid, key, f"{key} must be a boolean (true or false)")
        return v
    if not isinstance(v, str):
        _bad(rid, key, f"{key} must be a string")
    v = v.strip()
    if key in _UPPER:
        v = v.upper()
    if key in _PROFILE_VALIDATORS:
        regex, msg = _PROFILE_VALIDATORS[key]
        if not regex.match(v):
            _bad(rid, key, msg)
    if key == "email":
        try:
            _EMAIL.validate_python(v)
        except ValidationError:
            _bad(rid, key, "Invalid email format")
    if key in ("header_color", "accent_color") and not _COLOR_RE.match(v):
        _bad(rid, key, "Colour must be #RRGGBB hex")
    if key == "date_format" and v not in _DATE_FORMATS:
        _bad(rid, key, f"date_format must be one of: {', '.join(_DATE_FORMATS)}")
    if key == "bill_logo_url" and not v.startswith("https://"):
        _bad(rid, key, "bill_logo_url must start with https://")
    return v


def _collect_updates(rid, body):
    set_dict, ignored = {}, []
    for k, v in body.items():
        if k == "bill_settings":
            continue
        if k in _IDENTITY_FIELDS or k not in _TOP_FIELDS:
            ignored.append(k)
        elif not _is_blank(v):
            set_dict[k] = _clean(rid, k, v)
    if "bill_settings" in body:
        bs_in = body["bill_settings"]
        if bs_in is not None and not isinstance(bs_in, dict):
            _bad(rid, "bill_settings", "bill_settings must be an object")
        for k, v in (bs_in or {}).items():
            if k not in _BILL_SETTINGS_KEYS:
                ignored.append(f"bill_settings.{k}")
            elif not _is_blank(v):
                set_dict[f"bill_settings.{k}"] = _clean(rid, k, v)
    return set_dict, ignored


def _apply_defaults(user, set_dict):
    # CR-129: R-8 smart defaults — only fill keys that are blank in DB and not in this push
    existing_bs = user.get("bill_settings") or {}
    for k, d in _BS_DEFAULTS.items():
        if _is_blank(existing_bs.get(k)) and f"bill_settings.{k}" not in set_dict:
            set_dict[f"bill_settings.{k}"] = d
    phone = set_dict.get("phone") or user.get("phone")
    if phone and _is_blank(existing_bs.get("footer_contact")) and "bill_settings.footer_contact" not in set_dict:
        set_dict["bill_settings.footer_contact"] = phone


@router.put("/{restaurant_id}")
async def update_restaurant_profile(
    restaurant_id: str,
    body: dict,
    pos_id: str = Query("0001"),  # CR-129: P-1
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    """CR-129: POS pushes profile / bill-settings. Blank/null/missing preserve stored values."""
    _verify_provision_secret(x_pos_provision_secret)
    user = await db.users.find_one({"pos_id": pos_id, "restaurant_id": restaurant_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    set_dict, ignored = _collect_updates(restaurant_id, body)
    if not set_dict:
        return {"updated": False, "user_id": user["id"], "updated_fields": [], "ignored_fields": ignored}

    _apply_defaults(user, set_dict)
    set_dict["profile_updated_by"] = "pos"  # CR-129: R-9 audit
    set_dict["profile_updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.users.update_one({"id": user["id"]}, {"$set": set_dict})

    updated_fields = sorted(k for k in set_dict if k not in _AUDIT_FIELDS)
    logger.info("CR-129 pos_profile updated rid=%s fields=%d", restaurant_id, len(updated_fields))
    return {"updated": True, "user_id": user["id"], "updated_fields": updated_fields, "ignored_fields": ignored}


# CR-129: E-2 export (R-10 allowlist — secrets are never read from Mongo)
_EXPORT_PROJECTION = {"_id": 0, "pos_id": 1, "restaurant_id": 1,
                      **{f: 1 for f in _TOP_FIELDS}, "bill_settings": 1,
                      "profile_updated_by": 1, "profile_updated_at": 1}


def _export_doc(u):
    bs = u.get("bill_settings") or {}
    return {
        **{k: u.get(k, "") for k in ("pos_id", "restaurant_id", *sorted(_TOP_FIELDS))},
        "bill_settings": {k: bs[k] for k in sorted(_BILL_SETTINGS_KEYS) if k in bs},
        "profile_updated_by": u.get("profile_updated_by", ""),
        "profile_updated_at": u.get("profile_updated_at", ""),
    }


@router.get("/export")  # CR-129: bulk (Q6) — static path
async def export_all_restaurants(
    pos_id: str = Query("0001"),
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    docs = await db.users.find({"pos_id": pos_id}, _EXPORT_PROJECTION).to_list(None)
    return {"count": len(docs), "restaurants": [_export_doc(u) for u in docs]}


@router.get("/{restaurant_id}/export")  # CR-129: single
async def export_restaurant(
    restaurant_id: str,
    pos_id: str = Query("0001"),
    x_pos_provision_secret: Optional[str] = Header(None, alias="X-POS-Provision-Secret"),
):
    _verify_provision_secret(x_pos_provision_secret)
    u = await db.users.find_one({"pos_id": pos_id, "restaurant_id": restaurant_id}, _EXPORT_PROJECTION)
    if not u:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return _export_doc(u)
