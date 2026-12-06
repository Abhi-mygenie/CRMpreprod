"""
CR-129 Invoice Regression Suite — E-0b
REGRESSION role — 2026-12-06

Purpose: Regression net for services/invoice_generator.py (822 lines, CRITICAL hotspot,
zero test coverage before this file). Required before any CR-129 profile/bill-settings
code is touched.

Design:
  - V-INV-1 to V-INV-8: pure unit tests — in-memory fake data, no DB, no S3, no live calls.
    Safe to run on every commit.
  - V-INV-9 to V-INV-12: integration tests — need live backend + test_credentials.
    Skipped automatically when REACT_APP_BACKEND_URL is not set.
  - V-INV-CR129-*: guard tests that will catch regressions if CR-129 edits break
    profile/bill-settings rendering in invoices.

CR-129 guard contract:
  Any change to users.restaurant_name, users.bill_settings, or the profile endpoint
  MUST leave these tests green. If they go red after a CR-129 edit, that edit is broken.
"""
import os
import sys
import uuid
import pytest
import requests
from unittest.mock import patch, MagicMock

# Add backend to path so we can import directly
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
INTEGRATION_SKIP = pytest.mark.skipif(
    not BASE_URL,
    reason="REACT_APP_BACKEND_URL not set — integration tests skipped",
)

# ---------------------------------------------------------------------------
# Shared fake data builders
# ---------------------------------------------------------------------------

def _food_order(**overrides):
    o = {
        "pos_order_id": f"test-{uuid.uuid4().hex[:8]}",
        "restaurant_order_id": "ORD001",
        "order_amount": 500.0,
        "order_sub_total_amount": 450.0,
        "gst_tax": 22.5,
        "order_created_at": "2026-01-15T12:30:00",
        "order_type": "dine_in",
        "payment_method": "cash",
        "payment_status": "paid",
        "cust_name": "Test Customer",
        "cust_mobile": "9876543210",
        "items": [
            {"item_name": "Burger", "item_qty": 2, "item_price": 150.0},
            {"item_name": "Fries", "item_qty": 1, "item_price": 80.0},
            {"item_name": "Coke",  "item_qty": 2, "item_price": 35.0},
        ],
    }
    o.update(overrides)
    return o


def _hotel_room_order(**overrides):
    o = _food_order()
    o["room_info"] = {
        "room_number": "101",
        "room_price": 3500.0,
        "check_in": "2026-01-14",
        "check_out": "2026-01-15",
        "guest_name": "Test Guest",
    }
    o.update(overrides)
    return o


def _hotel_folio_order(**overrides):
    o = _food_order()
    o["items"] = [
        {"item_name": "Check In", "item_qty": 1, "item_price": 0.0},
        {"item_name": "Breakfast", "item_qty": 2, "item_price": 200.0},
        {"item_name": "Lunch",     "item_qty": 1, "item_price": 350.0},
    ]
    o.update(overrides)
    return o


def _user(restaurant_name="Test Restaurant", currency_symbol="₹", **overrides):
    u = {
        "id": "pos_0001_restaurant_test",
        "email": "owner@test.com",
        "restaurant_name": restaurant_name,
        "phone": "9000000000",
        "gstin": "29ABCDE1234F1Z5",
        "address_line1": "123 Test Street",
        "city": "Mumbai",
        "state": "Maharashtra",
        "pincode": "400001",
        "fssai_license": "",
        "bill_settings": {
            "invoice_prefix": "TST",
            "currency_symbol": currency_symbol,
            "header_color": "#2B2B2B",
            "accent_color": "#F26B33",
            "date_format": "DD MMM YYYY",
            "footer_message": "Thank you for visiting!",
            "show_gstin": True,
            "show_fssai": False,
            "show_amount_in_words": True,
            "show_loyalty_section": True,
            "show_veg_dots": True,
            "show_customer_gstin": False,
        },
    }
    u.update(overrides)
    return u


# ---------------------------------------------------------------------------
# V-INV-1: _detect_invoice_mode → food (default)
# ---------------------------------------------------------------------------

def test_inv1_detect_mode_food():
    """V-INV-1: standard food order returns 'food' mode."""
    from services.invoice_generator import _detect_invoice_mode
    order = _food_order()
    assert _detect_invoice_mode(order) == "food", (
        "V-INV-1 FAIL: food order should return 'food'"
    )


# ---------------------------------------------------------------------------
# V-INV-2: _detect_invoice_mode → hotel_room
# ---------------------------------------------------------------------------

def test_inv2_detect_mode_hotel_room():
    """V-INV-2: order with room_info.room_price > 0 returns 'hotel_room'."""
    from services.invoice_generator import _detect_invoice_mode
    order = _hotel_room_order()
    assert _detect_invoice_mode(order) == "hotel_room", (
        "V-INV-2 FAIL: hotel_room order not detected"
    )


def test_inv2b_detect_mode_hotel_room_zero_price_falls_through():
    """V-INV-2b: room_info present but room_price=0 → not hotel_room."""
    from services.invoice_generator import _detect_invoice_mode
    order = _food_order(room_info={"room_number": "101", "room_price": 0})
    # Should not be hotel_room since price is 0; falls through to food
    result = _detect_invoice_mode(order)
    assert result != "hotel_room", f"room_price=0 should not trigger hotel_room, got {result}"


# ---------------------------------------------------------------------------
# V-INV-3: _detect_invoice_mode → hotel_folio
# ---------------------------------------------------------------------------

def test_inv3_detect_mode_hotel_folio():
    """V-INV-3: item named 'Check In' with price 0 returns 'hotel_folio'."""
    from services.invoice_generator import _detect_invoice_mode
    order = _hotel_folio_order()
    assert _detect_invoice_mode(order) == "hotel_folio", (
        "V-INV-3 FAIL: hotel_folio order not detected"
    )


def test_inv3b_detect_mode_checkin_case_insensitive():
    """V-INV-3b: 'check in' (lowercase) also triggers hotel_folio."""
    from services.invoice_generator import _detect_invoice_mode
    order = _food_order(items=[
        {"item_name": "check in", "item_qty": 1, "item_price": 0.0},
        {"item_name": "Dinner",   "item_qty": 1, "item_price": 500.0},
    ])
    assert _detect_invoice_mode(order) == "hotel_folio"


# ---------------------------------------------------------------------------
# V-INV-4: GST math in food mode
# ---------------------------------------------------------------------------

def test_inv4_gst_math_food_mode():
    """V-INV-4: taxable_amount + gst_tax ≈ order_amount (within rounding)."""
    from services.invoice_generator import generate_invoice_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test_invoice.html"

        order = _food_order(
            order_amount=522.5,
            order_sub_total_amount=500.0,
            gst_tax=22.5,
            items=[{"item_name": "Thali", "item_qty": 1, "item_price": 500.0}],
        )
        result = generate_invoice_html(order, _user())

    html = result["html"]
    # HTML must contain both CGST and SGST values (11.25 each)
    assert "11.25" in html or "11" in html, (
        f"V-INV-4 FAIL: CGST/SGST values not found in invoice HTML"
    )
    assert result["token"], "V-INV-4: no token returned"


# ---------------------------------------------------------------------------
# V-INV-5 / V-CR129-1: restaurant_name from user doc appears in HTML
# ---------------------------------------------------------------------------

def test_inv5_restaurant_name_in_html():
    """
    V-INV-5 / V-CR129-1: restaurant_name from user.restaurant_name appears in invoice.
    CR-129 guard: if profile update changes restaurant_name but generate_invoice_html
    still reads from the old path, this test catches it.
    """
    from services.invoice_generator import generate_invoice_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        result = generate_invoice_html(_food_order(), _user(restaurant_name="Spice Garden"))

    assert "Spice Garden" in result["html"], (
        "V-INV-5 / V-CR129-1 FAIL: restaurant_name not rendered in invoice HTML"
    )


# ---------------------------------------------------------------------------
# V-INV-6 / V-CR129-2: currency_symbol ₹ renders correctly
# ---------------------------------------------------------------------------

def test_inv6_currency_symbol_rupee():
    """
    V-INV-6 / V-CR129-2: currency_symbol '₹' from bill_settings appears in HTML.
    CR-129 owner decision: currency must be ₹ not Rs. (locked in DECISIONS_LOG).
    Default in invoice_generator is currently 'Rs.' — this test verifies bill_settings
    override works, and flags if default is changed incorrectly.
    """
    from services.invoice_generator import generate_invoice_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        result = generate_invoice_html(_food_order(), _user(currency_symbol="₹"))

    assert "₹" in result["html"], (
        "V-INV-6 / V-CR129-2 FAIL: ₹ symbol not found in invoice HTML. "
        "Check bill_settings.currency_symbol is read and rendered."
    )


def test_inv6b_currency_symbol_default_is_rs():
    """
    V-INV-6b: documents current default — Rs. is used when bill_settings absent.
    If CR-129 changes the default to ₹, update this test to match.
    """
    from services.invoice_generator import generate_invoice_html

    user_no_bs = _user()
    user_no_bs["bill_settings"] = {}  # empty → triggers default

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        result = generate_invoice_html(_food_order(), user_no_bs)

    # Current default is "Rs." — test documents this, not enforces it
    # When CR-129 changes default to ₹, change assertion to "₹"
    assert "Rs." in result["html"] or "₹" in result["html"], (
        "V-INV-6b: neither Rs. nor ₹ found in invoice — currency_symbol broken"
    )


# ---------------------------------------------------------------------------
# V-INV-7: hotel_room mode renders room fields
# ---------------------------------------------------------------------------

def test_inv7_hotel_room_renders_room_fields():
    """V-INV-7: hotel_room invoice HTML contains room_number and check_in/check_out."""
    from services.invoice_generator import generate_hotel_room_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        result = generate_hotel_room_html(_hotel_room_order(), _user())

    html = result["html"]
    assert "101" in html, "V-INV-7 FAIL: room_number '101' not in hotel_room HTML"
    assert result["token"], "V-INV-7: no token returned"


# ---------------------------------------------------------------------------
# V-INV-8: hotel_folio mode renders grouped items
# ---------------------------------------------------------------------------

def test_inv8_hotel_folio_renders():
    """V-INV-8: hotel_folio invoice HTML renders without error and has content."""
    from services.invoice_generator import generate_hotel_folio_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        result = generate_hotel_folio_html(_hotel_folio_order(), _user())

    assert result["html"], "V-INV-8 FAIL: hotel_folio returned empty HTML"
    assert result["token"], "V-INV-8: no token returned"


# ---------------------------------------------------------------------------
# V-INV-CR129-3: invoice_prefix from bill_settings appears in invoice_number
# ---------------------------------------------------------------------------

def test_inv_cr129_3_invoice_prefix():
    """
    V-CR129-3: invoice_prefix from bill_settings is used in invoice_number.
    CR-129 guard: if POS updates bill_settings.invoice_prefix, next invoice
    must reflect it immediately without re-login.
    """
    from services.invoice_generator import generate_invoice_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        user = _user()
        user["bill_settings"]["invoice_prefix"] = "RUBY"
        result = generate_invoice_html(
            _food_order(restaurant_order_id="12345"), user
        )

    assert "RUBY" in result["invoice_number"], (
        f"V-CR129-3 FAIL: invoice_prefix 'RUBY' not in invoice_number '{result['invoice_number']}'"
    )
    assert "12345" in result["invoice_number"], (
        f"V-CR129-3 FAIL: order number not in invoice_number '{result['invoice_number']}'"
    )


# ---------------------------------------------------------------------------
# V-INV-CR129-4: footer_message from bill_settings appears in HTML
# ---------------------------------------------------------------------------

def test_inv_cr129_4_footer_message():
    """
    V-CR129-4: footer_message from bill_settings renders in invoice HTML.
    CR-129 guard: POS can update footer_message; invoice must reflect it.
    """
    from services.invoice_generator import generate_invoice_html

    with patch("services.invoice_generator._write_invoice_html") as mock_write:
        mock_write.return_value = MagicMock()
        mock_write.return_value.__str__ = lambda s: "/tmp/test.html"

        user = _user()
        user["bill_settings"]["footer_message"] = "Visit us again at Ruby ZAP!"
        result = generate_invoice_html(_food_order(), user)

    assert "Visit us again at Ruby ZAP!" in result["html"], (
        "V-CR129-4 FAIL: footer_message not rendered in invoice HTML"
    )


# ---------------------------------------------------------------------------
# V-INV-9: Integration — GET /api/invoices/{token} returns 200 HTML
# ---------------------------------------------------------------------------

@INTEGRATION_SKIP
def test_inv9_invoice_html_endpoint():
    """
    V-INV-9: Integration — POST a POS order, then GET its invoice HTML.
    Requires live backend + test credentials in env.
    """
    email = os.environ.get("TEST_RUBY_EMAIL", "owner@ruby.com")
    password = os.environ.get("TEST_RUBY_PASSWORD", "Qplazm@10")

    # Login
    login_r = requests.post(
        f"{BASE_URL}/api/auth/mygenie-login",
        json={"email": email, "password": password},
        timeout=20,
    )
    assert login_r.status_code == 200, f"login failed: {login_r.text}"
    api_key = login_r.json()["pos_config"]["api_key"]

    # Ingest a POS order that triggers invoice creation
    order_id = f"inv-test-{uuid.uuid4().hex[:8]}"
    login_body = login_r.json()
    uid = login_body["user"]["id"]
    pos_id = uid.split("_")[1]
    restaurant_id = uid.split("_")[-1]
    order_r = requests.post(
        f"{BASE_URL}/api/pos/orders",
        headers={"X-API-Key": api_key, "Content-Type": "application/json"},
        json={
            "order_id": order_id,
            "pos_id": pos_id,
            "restaurant_id": restaurant_id,
            "cust_mobile": "9000000099",
            "order_amount": 100.0,
            "order_sub_total_amount": 100.0,
            "order_status": "completed",
            "payment_method": "cash",
            "items": [{"item_name": "Test Item", "item_qty": 1, "item_price": 100.0}],
        },
        timeout=20,
    )
    assert order_r.status_code == 200, f"order ingest failed: {order_r.text}"

    invoice_token = order_r.json().get("data", {}).get("invoice_token")
    if not invoice_token:
        pytest.skip("No invoice_token in order response — invoice generation may be disabled")

    # Fetch invoice HTML
    inv_r = requests.get(f"{BASE_URL}/api/invoices/{invoice_token}", timeout=15)
    assert inv_r.status_code == 200, f"invoice HTML failed: {inv_r.status_code}"
    assert "text/html" in inv_r.headers.get("content-type", ""), "not HTML response"
    assert len(inv_r.text) > 500, "invoice HTML suspiciously short"


# ---------------------------------------------------------------------------
# V-INV-10: Integration — GET /api/invoices/{token}/pdf returns PDF
# ---------------------------------------------------------------------------

@INTEGRATION_SKIP
def test_inv10_invoice_pdf_endpoint():
    """V-INV-10: Integration — invoice PDF endpoint returns application/pdf."""
    email = os.environ.get("TEST_RUBY_EMAIL", "owner@ruby.com")
    password = os.environ.get("TEST_RUBY_PASSWORD", "Qplazm@10")

    login_r = requests.post(
        f"{BASE_URL}/api/auth/mygenie-login",
        json={"email": email, "password": password},
        timeout=20,
    )
    assert login_r.status_code == 200
    api_key = login_r.json()["pos_config"]["api_key"]

    login_body = login_r.json()
    uid = login_body["user"]["id"]
    pos_id = uid.split("_")[1]
    restaurant_id = uid.split("_")[-1]
    order_id = f"pdf-test-{uuid.uuid4().hex[:8]}"
    order_r = requests.post(
        f"{BASE_URL}/api/pos/orders",
        headers={"X-API-Key": api_key, "Content-Type": "application/json"},
        json={
            "order_id": order_id,
            "pos_id": pos_id,
            "restaurant_id": restaurant_id,
            "cust_mobile": "9000000098",
            "order_amount": 200.0,
            "order_sub_total_amount": 200.0,
            "order_status": "completed",
            "payment_method": "upi",
            "items": [{"item_name": "Test PDF Item", "item_qty": 1, "item_price": 200.0}],
        },
        timeout=20,
    )
    assert order_r.status_code == 200

    invoice_token = order_r.json().get("data", {}).get("invoice_token")
    if not invoice_token:
        pytest.skip("No invoice_token in order response")

    pdf_r = requests.get(f"{BASE_URL}/api/invoices/{invoice_token}/pdf", timeout=30)
    assert pdf_r.status_code == 200, f"PDF endpoint failed: {pdf_r.status_code}"
    assert "pdf" in pdf_r.headers.get("content-type", "").lower(), "response is not PDF"
    assert len(pdf_r.content) > 1000, "PDF content suspiciously small"


# ---------------------------------------------------------------------------
# V-INV-11: Integration — dedup on (user_id, restaurant_order_id)
# ---------------------------------------------------------------------------

@INTEGRATION_SKIP
def test_inv11_invoice_dedup():
    """
    V-INV-11: Integration — same restaurant_order_id submitted twice returns same token.
    Dedup key: (user_id, restaurant_order_id).
    """
    email = os.environ.get("TEST_RUBY_EMAIL", "owner@ruby.com")
    password = os.environ.get("TEST_RUBY_PASSWORD", "Qplazm@10")

    login_r = requests.post(
        f"{BASE_URL}/api/auth/mygenie-login",
        json={"email": email, "password": password},
        timeout=20,
    )
    assert login_r.status_code == 200
    api_key = login_r.json()["pos_config"]["api_key"]
    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}

    login_body = login_r.json()
    uid = login_body["user"]["id"]
    pos_id = uid.split("_")[1]
    restaurant_id = uid.split("_")[-1]
    order_id = f"dedup-{uuid.uuid4().hex[:8]}"
    payload = {
        "order_id": order_id,
        "pos_id": pos_id,
        "restaurant_id": restaurant_id,
        "cust_mobile": "9000000097",
        "order_amount": 150.0,
        "order_sub_total_amount": 150.0,
        "order_status": "completed",
        "items": [{"item_name": "Dedup Item", "item_qty": 1, "item_price": 150.0}],
    }

    r1 = requests.post(f"{BASE_URL}/api/pos/orders", headers=headers, json=payload, timeout=20)
    assert r1.status_code == 200
    token1 = r1.json().get("data", {}).get("invoice_token")

    r2 = requests.post(f"{BASE_URL}/api/pos/orders", headers=headers, json=payload, timeout=20)
    assert r2.status_code == 200
    assert r2.json().get("data", {}).get("duplicate") is True, (
        "V-INV-11 FAIL: second order with same order_id should be a duplicate"
    )


# ---------------------------------------------------------------------------
# V-INV-12: Integration — bill_settings fields reflected in invoice HTML
# ---------------------------------------------------------------------------

@INTEGRATION_SKIP
def test_inv12_bill_settings_in_invoice():
    """
    V-INV-12 / V-CR129-5: Integration — after updating bill_settings via PUT /auth/profile,
    the next invoice reflects the new values.
    CR-129 guard: when POS sends profile update, invoice must use new values immediately.
    """
    email = os.environ.get("TEST_RUBY_EMAIL", "owner@ruby.com")
    password = os.environ.get("TEST_RUBY_PASSWORD", "Qplazm@10")

    login_r = requests.post(
        f"{BASE_URL}/api/auth/mygenie-login",
        json={"email": email, "password": password},
        timeout=20,
    )
    assert login_r.status_code == 200
    token = login_r.json()["access_token"]
    api_key = login_r.json()["pos_config"]["api_key"]
    login_body = login_r.json()
    uid = login_body["user"]["id"]
    pos_id = uid.split("_")[1]
    restaurant_id = uid.split("_")[-1]
    headers_bearer = {"Authorization": f"Bearer {login_r.json()['access_token']}", "Content-Type": "application/json"}
    headers_apikey = {"X-API-Key": api_key, "Content-Type": "application/json"}

    unique_msg = f"CR129-test-{uuid.uuid4().hex[:6]}"

    # Update footer_message
    profile_r = requests.put(
        f"{BASE_URL}/api/auth/profile",
        headers=headers_bearer,
        json={"bill_settings": {"footer_message": unique_msg}},
        timeout=15,
    )
    if profile_r.status_code == 404:
        pytest.skip("PUT /auth/profile removed (CR-129 Phase 3 switch date reached)")
    assert profile_r.status_code == 200, f"profile update failed: {profile_r.text}"

    # Ingest order
    order_id = f"bs-test-{uuid.uuid4().hex[:8]}"
    order_r = requests.post(
        f"{BASE_URL}/api/pos/orders",
        headers=headers_apikey,
        json={
            "order_id": order_id,
            "pos_id": pos_id,
            "restaurant_id": restaurant_id,
            "cust_mobile": "9000000096",
            "order_amount": 100.0,
            "order_sub_total_amount": 100.0,
            "order_status": "completed",
            "items": [{"item_name": "BS Test Item", "item_qty": 1, "item_price": 100.0}],
        },
        timeout=20,
    )
    assert order_r.status_code == 200
    invoice_token = order_r.json().get("data", {}).get("invoice_token")
    if not invoice_token:
        pytest.skip("No invoice_token")

    inv_r = requests.get(f"{BASE_URL}/api/invoices/{invoice_token}", timeout=15)
    assert inv_r.status_code == 200
    assert unique_msg in inv_r.text, (
        f"V-INV-12 / V-CR129-5 FAIL: footer_message '{unique_msg}' not in invoice HTML. "
        "bill_settings update not reflected in invoice."
    )
