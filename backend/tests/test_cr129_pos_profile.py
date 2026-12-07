"""
CR-129 — POS profile receiver (A2) + export regression suite (E-0).

Live-HTTP tests against the running backend (pattern: test_cr118_provision.py).
Requires: REACT_APP_BACKEND_URL, POS_PROVISION_SECRET in env.
Synthetic tenant only (rid 99929) — never writes to real tenants.
"""
import os
import sys
import pytest
import requests
from pathlib import Path
from unittest.mock import patch, MagicMock
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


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
SECRET = os.environ.get("POS_PROVISION_SECRET", "")
RID = "99929"
PHONE = "9000099929"
H = {"X-POS-Provision-Secret": SECRET}
needs_secret = pytest.mark.skipif(not SECRET, reason="POS_PROVISION_SECRET not set")


def _put(body, rid=RID, headers=None, params=None):
    return requests.put(f"{BASE}/pos/restaurants/{rid}", json=body,
                        headers=H if headers is None else headers, params=params)


def _export(rid=RID):
    r = requests.get(f"{BASE}/pos/restaurants/{rid}/export", headers=H)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module", autouse=True)
def tenant():
    if not SECRET:
        return
    r = requests.post(f"{BASE}/pos/restaurants/provision", headers=H, json={
        "restaurant_id": RID, "restaurant_name": "CR129 Test", "email": "cr129@example.com",
    })
    assert r.status_code == 200, r.text


# ---------- T-1..T-4 auth / lookup ----------

def test_t1_no_secret_401():
    assert _put({"city": "X"}, headers={}).status_code == 401


def test_t2_wrong_secret_401():
    assert _put({"city": "X"}, headers={"X-POS-Provision-Secret": "wrong"}).status_code == 401


@needs_secret
def test_t3_unknown_rid_404():
    assert _put({"city": "X"}, rid="99999999").status_code == 404


@needs_secret
def test_t4_unknown_pos_id_404():
    assert _put({"city": "X"}, params={"pos_id": "9999"}).status_code == 404


# ---------- T-5..T-7 writes ----------

@needs_secret
def test_t5_top_level_write():
    r = _put({"phone": PHONE, "city": "Pune", "legal_name": "CR129 Legal Pvt Ltd"})
    assert r.status_code == 200, r.text
    assert r.json()["updated"] is True
    d = _export()
    assert d["city"] == "Pune" and d["legal_name"] == "CR129 Legal Pvt Ltd" and d["phone"] == PHONE


@needs_secret
def test_t6_nested_bill_settings_write():
    before = _export()["bill_settings"]
    r = _put({"bill_settings": {"footer_message": "CR129 thanks", "show_customer_gstin": False}})
    assert r.status_code == 200, r.text
    after = _export()["bill_settings"]
    assert after["footer_message"] == "CR129 thanks"
    assert after["show_customer_gstin"] is False
    for k in ("header_color", "accent_color", "currency_symbol"):
        if k in before:
            assert after[k] == before[k], f"{k} changed unexpectedly"


@needs_secret
def test_t7_links_write():
    links = {"einvoice_link": "https://e.example/129", "instagram_link": "https://ig.example/129",
             "google_review_link": "https://g.example/129", "feedback_link": "https://f.example/129"}
    assert _put(links).status_code == 200
    d = _export()
    for k, v in links.items():
        assert d[k] == v


# ---------- T-8..T-10 preserve rules (AC-3) ----------

@needs_secret
def test_t8_empty_string_preserves():
    _put({"city": "Pune"})
    r = _put({"city": "", "address_line1": "CR129 Street"})
    assert r.status_code == 200
    assert _export()["city"] == "Pune"


@needs_secret
def test_t9_null_preserves():
    r = _put({"city": None, "bill_settings": {"footer_message": None}})
    assert r.status_code == 200
    d = _export()
    assert d["city"] == "Pune" and d["bill_settings"]["footer_message"] == "CR129 thanks"


@needs_secret
def test_t10_missing_key_preserves():
    assert _put({"address_line2": "CR129 Area"}).status_code == 200
    d = _export()
    assert d["city"] == "Pune" and d["legal_name"] == "CR129 Legal Pvt Ltd"


# ---------- T-11..T-16 validation ----------

@needs_secret
def test_t11_bad_gstin_400():
    r = _put({"gstin": "BADGSTIN"})
    assert r.status_code == 400
    assert r.json()["detail"]["field"] == "gstin"


@needs_secret
def test_t12_lowercase_gstin_normalised():
    assert _put({"gstin": "29abcde1234f1z5"}).status_code == 200
    assert _export()["gstin"] == "29ABCDE1234F1Z5"


@needs_secret
def test_t13_bad_colour_400():
    r = _put({"bill_settings": {"header_color": "red"}})
    assert r.status_code == 400
    assert r.json()["detail"]["field"] == "bill_settings.header_color"


@needs_secret
def test_t14_date_format():
    assert _put({"bill_settings": {"date_format": "YYYY/DD"}}).status_code == 400
    assert _put({"bill_settings": {"date_format": "YYYY-MM-DD"}}).status_code == 200
    assert _export()["bill_settings"]["date_format"] == "YYYY-MM-DD"


@needs_secret
def test_t15_string_bool_400():
    r = _put({"bill_settings": {"show_gstin": "false"}})
    assert r.status_code == 400
    assert r.json()["detail"]["field"] == "bill_settings.show_gstin"


@needs_secret
def test_t16_http_logo_400():
    r = _put({"bill_settings": {"bill_logo_url": "http://insecure.example/logo.png"}})
    assert r.status_code == 400
    assert r.json()["detail"]["field"] == "bill_settings.bill_logo_url"


# ---------- T-17..T-20 edge cases ----------

@needs_secret
def test_t17_identity_fields_ignored():
    r = _put({"pos_id": "7777", "restaurant_id": "1", "city": "Pune"})
    assert r.status_code == 200
    assert {"pos_id", "restaurant_id"} <= set(r.json()["ignored_fields"])
    d = _export()
    assert d["pos_id"] == "0001" and d["restaurant_id"] == RID


@needs_secret
def test_t18_unknown_key_ignored():
    r = _put({"foo_bar": 1, "bill_settings": {"zzz": 1}, "city": "Pune"})
    assert r.status_code == 200
    assert "foo_bar" in r.json()["ignored_fields"]
    assert "bill_settings.zzz" in r.json()["ignored_fields"]


@needs_secret
def test_t19_empty_body_noop():
    r = _put({})
    assert r.status_code == 200
    assert r.json()["updated"] is False and r.json()["updated_fields"] == []


@needs_secret
def test_t20_bad_email_400():
    r = _put({"email": "not-an-email"})
    assert r.status_code == 400
    assert r.json()["detail"]["field"] == "email"


# ---------- T-21..T-22 defaults + audit ----------

@needs_secret
def test_t21_smart_defaults():
    bs = _export()["bill_settings"]
    assert bs["currency_symbol"] == "₹"
    assert bs["header_color"] == "#2B2B2B" and bs["accent_color"] == "#F26B33"
    assert bs["date_format"]  # set by default or by T-14
    for k in ("show_gstin", "show_fssai", "show_sac_code", "show_amount_in_words",
              "show_veg_dots", "show_loyalty_section"):
        assert bs[k] is True, k
    assert bs["footer_contact"] == PHONE
    assert "invoice_prefix" not in bs, "invoice_prefix must not be defaulted (R-8)"


@needs_secret
def test_t22_audit_fields():
    from pymongo import MongoClient
    _put({"city": "Pune"})
    c = MongoClient(os.environ["MONGO_URL"])
    u = c[os.environ["DB_NAME"]].users.find_one({"pos_id": "0001", "restaurant_id": RID},
                                                 {"_id": 0, "profile_updated_by": 1, "profile_updated_at": 1})
    c.close()
    assert u["profile_updated_by"] == "pos" and u["profile_updated_at"]


# ---------- T-23..T-25 export ----------

_SECRET_FIELDS = ("api_key", "password_hash", "mygenie_token", "meta_access_token", "authkey_api_key")


@needs_secret
def test_t23_single_export_allowlist():
    d = _export()
    for f in _SECRET_FIELDS:
        assert f not in d
    assert d["restaurant_id"] == RID and isinstance(d["bill_settings"], dict)


@needs_secret
def test_t24_bulk_export_allowlist():
    r = requests.get(f"{BASE}/pos/restaurants/export", headers=H)
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == len(data["restaurants"]) and data["count"] >= 1
    for f in _SECRET_FIELDS:
        assert f not in r.text
    assert any(x["restaurant_id"] == RID for x in data["restaurants"])


def test_t25_export_no_secret_401():
    assert requests.get(f"{BASE}/pos/restaurants/{RID}/export").status_code == 401
    assert requests.get(f"{BASE}/pos/restaurants/export").status_code == 401


# ---------- T-26 invoice default ₹ ----------

def test_t26_invoice_default_rupee():
    from services.invoice_generator import generate_invoice_html
    from tests.test_cr129_invoice_regression import _food_order, _user
    u = _user()
    u["bill_settings"] = {}
    with patch("services.invoice_generator._write_invoice_html") as w:
        w.return_value = MagicMock()
        html = generate_invoice_html(_food_order(), u)["html"]
    assert "₹" in html and "Rs." not in html


# ---------- T-27 campaign variable reads new link (AC-5) ----------
# Campaign resolver (routers/campaigns.py brand_data) reads users.google_review_link straight
# from DB each send — so verifying the DB value via export proves no re-login is needed.

@needs_secret
def test_t27_campaign_link_no_relogin():
    assert _put({"google_review_link": "https://g.example/129-new"}).status_code == 200
    assert _export()["google_review_link"] == "https://g.example/129-new"
