"""
CR-129 — POS → CRM profile receiver + export regression suite (E-0).

Live-HTTP tests against the running backend (pattern: test_cr118_provision.py).
Requires: REACT_APP_BACKEND_URL, POS_PROVISION_SECRET in env.
Synthetic tenant: restaurant_id 99929 (never Ruby — P-5).
"""
import os
import sys
import uuid
import pytest
import requests
from pathlib import Path
from unittest.mock import patch, MagicMock
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(Path(__file__).parent.parent / ".env")


def _base():
    url = os.environ.get("REACT_APP_BACKEND_URL")
    if not url:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    url = line.split("=", 1)[1].strip().strip('"')
    url = (url or "http://localhost:8001").rstrip("/")
    return url if url.endswith("/api") else f"{url}/api"


BASE = _base()
SECRET = os.environ["POS_PROVISION_SECRET"]  # CR-129: fail fast — gate must not silently skip
RID = "99929"
H = {"X-POS-Provision-Secret": SECRET}
URL = f"{BASE}/pos/restaurants/{RID}"


def _put(body, rid=RID, pos_id=None, headers=H):
    params = {"pos_id": pos_id} if pos_id else None
    return requests.put(f"{BASE}/pos/restaurants/{rid}", json=body, params=params, headers=headers, timeout=15)


def _export():
    r = requests.get(f"{URL}/export", headers=H, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module", autouse=True)
def tenant():
    r = requests.post(f"{BASE}/pos/restaurants/provision", json={
        "restaurant_id": RID, "restaurant_name": "CR129 Test",
        "email": "cr129@example.com", "phone": "9000099929",
    }, headers=H, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()


# ---- T-1..T-4 auth / lookup ----
def test_t1_no_secret_401():
    assert _put({"city": "X"}, headers={}).status_code == 401


def test_t2_wrong_secret_401():
    assert _put({"city": "X"}, headers={"X-POS-Provision-Secret": "wrong"}).status_code == 401


def test_t3_unknown_rid_404():
    assert _put({"city": "X"}, rid="99999999").status_code == 404


def test_t4_unknown_pos_id_404():
    assert _put({"city": "X"}, pos_id="0002").status_code == 404


# ---- T-21 smart defaults (runs early: first push on a fresh tenant) ----
def test_t21_smart_defaults():
    r = _put({"bill_settings": {"tagline": "Since 2026"}})
    assert r.status_code == 200, r.text
    bs = _export()["bill_settings"]
    assert bs["currency_symbol"] == "₹"
    assert bs["date_format"] in {"DD MMM YYYY", "DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"}
    for k in ("show_gstin", "show_fssai", "show_sac_code", "show_customer_gstin",
              "show_amount_in_words", "show_veg_dots", "show_loyalty_section"):
        assert isinstance(bs[k], bool)
    assert bs["header_color"] and bs["accent_color"]
    assert bs["footer_contact"]
    assert "invoice_prefix" not in bs


# ---- T-5..T-7 writes ----
def test_t5_top_level_write():
    r = _put({"city": "Pune", "legal_name": "CR129 Pvt Ltd"})
    assert r.status_code == 200 and r.json()["updated"] is True
    d = _export()
    assert d["city"] == "Pune" and d["legal_name"] == "CR129 Pvt Ltd"


def test_t6_nested_bill_settings_write():
    before = _export()["bill_settings"]
    r = _put({"bill_settings": {"footer_message": "Come again", "show_veg_dots": False}})
    assert r.status_code == 200
    after = _export()["bill_settings"]
    assert after["footer_message"] == "Come again" and after["show_veg_dots"] is False
    for k, v in before.items():
        if k not in ("footer_message", "show_veg_dots"):
            assert after.get(k) == v, k


def test_t7_links_write():
    links = {
        "einvoice_link": "https://e.example.com/1", "instagram_link": "https://instagram.com/cr129",
        "google_review_link": "https://g.page/cr129", "feedback_link": "https://f.example.com/1",
    }
    assert _put(links).status_code == 200
    d = _export()
    for k, v in links.items():
        assert d[k] == v


# ---- T-8..T-10 preserve rules ----
def test_t8_empty_string_preserves():
    _put({"city": "Nashik"})
    _put({"city": ""})
    assert _export()["city"] == "Nashik"


def test_t9_null_preserves():
    _put({"city": "Nagpur", "bill_settings": {"tagline": "Keep me", "show_gstin": True}})
    _put({"city": None, "bill_settings": {"tagline": None, "show_gstin": None}})
    d = _export()
    assert d["city"] == "Nagpur"
    assert d["bill_settings"]["tagline"] == "Keep me" and d["bill_settings"]["show_gstin"] is True


def test_t10_missing_key_preserves():
    _put({"address_line1": "1 CR Street"})
    _put({"city": "Thane"})
    assert _export()["address_line1"] == "1 CR Street"


# ---- T-11..T-16 validation ----
def _assert_400(body, field):
    r = _put(body)
    assert r.status_code == 400, r.text
    assert r.json()["detail"]["field"] == field


def test_t11_bad_gstin_400():
    _assert_400({"gstin": "BADGSTIN"}, "gstin")


def test_t12_lowercase_gstin_normalised():
    assert _put({"gstin": "29abcde1234f1z5"}).status_code == 200
    assert _export()["gstin"] == "29ABCDE1234F1Z5"


def test_t13_bad_colour_400():
    _assert_400({"bill_settings": {"header_color": "red"}}, "header_color")


def test_t14_date_format():
    _assert_400({"bill_settings": {"date_format": "YYYY/DD/MM"}}, "date_format")
    assert _put({"bill_settings": {"date_format": "YYYY-MM-DD"}}).status_code == 200
    assert _export()["bill_settings"]["date_format"] == "YYYY-MM-DD"


def test_t15_string_bool_400():
    _assert_400({"bill_settings": {"show_gstin": "false"}}, "show_gstin")


def test_t16_non_https_logo_400():
    _assert_400({"bill_settings": {"bill_logo_url": "http://x.com/logo.png"}}, "bill_logo_url")


# ---- T-17..T-20 edge cases ----
def test_t17_identity_in_body_ignored():
    r = _put({"pos_id": "0002", "restaurant_id": "1", "city": "Pune"})
    assert r.status_code == 200
    assert {"pos_id", "restaurant_id"} <= set(r.json()["ignored_fields"])
    d = _export()
    assert d["pos_id"] == "0001" and d["restaurant_id"] == RID


def test_t18_unknown_key_ignored():
    r = _put({"foo": "bar", "bill_settings": {"baz": 1}, "city": "Pune"})
    assert r.status_code == 200
    assert "foo" in r.json()["ignored_fields"] and "bill_settings.baz" in r.json()["ignored_fields"]


def test_t19_empty_body_noop():
    before = _export()["profile_updated_at"]
    r = _put({})
    assert r.status_code == 200 and r.json()["updated"] is False
    assert _export()["profile_updated_at"] == before


def test_t20_bad_email_400():
    _assert_400({"email": "not-an-email"}, "email")


# ---- T-22 audit ----
def test_t22_audit_fields():
    _put({"city": "Pune"})
    d = _export()
    assert d["profile_updated_by"] == "pos" and d["profile_updated_at"]


# ---- T-23..T-25 export ----
_SECRETS = ("api_key", "password_hash", "mygenie_token", "meta_access_token")


def test_t23_single_export_allowlist():
    d = _export()
    for s in _SECRETS:
        assert s not in d


def test_t24_bulk_export_allowlist():
    r = requests.get(f"{BASE}/pos/restaurants/export", headers=H, timeout=30)
    assert r.status_code == 200
    j = r.json()
    assert j["count"] == len(j["restaurants"]) and j["count"] >= 1
    assert any(x["restaurant_id"] == RID for x in j["restaurants"])
    for x in j["restaurants"]:
        for s in _SECRETS:
            assert s not in x


def test_t25_export_no_secret_401():
    assert requests.get(f"{URL}/export", timeout=15).status_code == 401
    assert requests.get(f"{BASE}/pos/restaurants/export", timeout=15).status_code == 401


# ---- T-26 invoice fallback ₹ (unit) ----
def test_t26_invoice_currency_fallback_rupee():
    from services.invoice_generator import generate_invoice_html
    order = {
        "pos_order_id": f"t-{uuid.uuid4().hex[:8]}", "restaurant_order_id": "ORD129",
        "order_amount": 500.0, "order_sub_total_amount": 450.0, "gst_tax": 22.5,
        "order_created_at": "2026-01-15T12:30:00", "order_type": "dine_in",
        "payment_method": "cash", "payment_status": "paid",
        "items": [{"item_name": "Burger", "item_qty": 2, "item_price": 225.0}],
    }
    user = {"id": "pos_0001_restaurant_t", "restaurant_name": "No BS", "phone": "9000000000"}
    with patch("services.invoice_generator._write_invoice_html") as w:
        w.return_value = MagicMock()
        html = generate_invoice_html(order, user)["html"]
    assert "₹" in html and "Rs." not in html


# ---- T-27 campaign variables read fresh from DB (AC-5) ----
def test_t27_campaign_link_no_relogin():
    # CR-129: campaigns.py reads google_review_link straight from db.users at send time
    src = (Path(__file__).parent.parent / "routers" / "campaigns.py").read_text()
    assert '"google_review_link": 1' in src and "db.users.find_one" in src
    new = f"https://g.page/cr129-{uuid.uuid4().hex[:6]}"
    assert _put({"google_review_link": new}).status_code == 200
    assert _export()["google_review_link"] == new
