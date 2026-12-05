"""
CR-128 — Send-Channel Resolution Regression Suite (E-0)

Pure unit tests: fake in-memory DB, monkeypatched send_single_message.
No network, no real Mongo, no real WhatsApp sends.
MYGENIE_AUTHKEY_API_KEY set via monkeypatch.setenv to a dummy value.

Verification matrix V-1 … V-12 from the Implementation Plan.
V-2, V-6, V-7 (unchanged behaviour) must PASS on current code before E-1.
Remaining tests PASS only after E-1..E-5.
"""

import pytest
import pytest_asyncio
import os
import sys
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import dataclass
from typing import Optional, Dict
from pathlib import Path

# CR-128: Load backend .env so module-level os.environ[] reads succeed
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

# CR-128: auto mode so @pytest.mark.asyncio works without per-test annotation
pytestmark = pytest.mark.asyncio


# ── Helpers: fake DB + fake SendResult ──────────────────────────────

@dataclass
class FakeSendResult:
    success: bool = True
    phone: str = "917505242216"
    message_id: Optional[str] = "fake_msg_id_001"
    error: Optional[str] = None
    response_data: Optional[Dict] = None
    http_status: Optional[int] = 200
    raw_response: Optional[Dict] = None


class FakeCollection:
    """Dict-backed async collection (find_one / insert_one / update_one)."""

    def __init__(self, docs=None):
        self._docs = list(docs or [])

    async def find_one(self, query, projection=None):
        for doc in self._docs:
            if all(doc.get(k) == v for k, v in query.items()):
                if projection:
                    # Handle MongoDB projection: {_id: 0} = exclude _id only
                    # {field: 1} = include only listed fields
                    excludes = {k for k, v in projection.items() if v == 0}
                    includes = {k for k, v in projection.items() if v == 1}
                    if includes:
                        return {k: v for k, v in doc.items() if k in includes}
                    elif excludes:
                        return {k: v for k, v in doc.items() if k not in excludes}
                return {k: v for k, v in doc.items() if k != "_id"}
        return None

    async def insert_one(self, doc):
        self._docs.append(doc)
        return MagicMock(inserted_id="fake_id")

    async def update_one(self, query, update, **kwargs):
        return MagicMock(matched_count=0, modified_count=0)

    async def create_index(self, *args, **kwargs):
        pass


class FakeDB:
    """Minimal DB double with the collections trigger_whatsapp_event needs."""

    def __init__(self, users=None, event_map=None, var_map=None,
                 templates=None, custom_templates=None, logs=None):
        self.users = FakeCollection(users or [])
        self.whatsapp_event_template_map = FakeCollection(event_map or [])
        self.whatsapp_template_variable_map = FakeCollection(var_map or [])
        self.templates = FakeCollection(templates or [])
        self.custom_templates = FakeCollection(custom_templates or [])
        self.whatsapp_message_logs = FakeCollection(logs or [])


# ── Fixtures ────────────────────────────────────────────────────────

DUMMY_MYGENIE_KEY = "mygenie_test_key_12345"
OWN_KEY = "restaurant_own_key_abcde"
USER_ID = "pos_0001_restaurant_672"
PLATFORM_DEFAULT_UID = "__platform_default__"
TEMPLATE_WID = "57067"

CUSTOMER = {
    "id": "cust_001",
    "name": "Test Customer",
    "phone": "7505242216",
    "country_code": "91",
    "total_points": 100,
    "total_visits": 5,
    "total_spent": 2500.0,
}

EVENT_DATA = {"order_id": "ORD-001", "amount": 500}


def _user_doc(authkey_api_key=None, invoice_whatsapp_enabled=None):
    """Build a fake users doc."""
    doc = {
        "id": USER_ID,
        "restaurant_name": "Krunch N Grill",
        "einvoice_link": "https://crm.example.com/invoice/TOKEN",
        "instagram_link": "",
        "google_review_link": "",
        "feedback_link": "",
    }
    if authkey_api_key:
        doc["authkey_api_key"] = authkey_api_key
    if invoice_whatsapp_enabled is not None:
        doc["invoice_whatsapp_enabled"] = invoice_whatsapp_enabled
    return doc


def _event_map(user_id, event_key="send_bill", template_id=TEMPLATE_WID, enabled=True):
    return {
        "user_id": user_id,
        "event_key": event_key,
        "template_id": template_id,
        "template_name": "invoice_template",
        "is_enabled": enabled,
    }


def _var_map(user_id, template_id=TEMPLATE_WID):
    return {
        "user_id": user_id,
        "template_id": template_id,
        "mappings": {
            "{{1}}": "customer_name",
            "{{2}}": "restaurant_name",
            "{{3}}": "einvoice_link",
        },
        "modes": {},
    }


# ════════════════════════════════════════════════════════════════════
# V-2: send_bill, toggle MISSING, own key (D1 → ON) — UNCHANGED BEHAVIOUR
#   Must PASS on current code (before E-1).
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v2_send_bill_toggle_missing_own_key():
    """V-2: own key + no toggle field → D1 says ON → sent via own key.
    On CURRENT code (pre-CR-128): own key present → sends normally (unchanged).
    """
    from core.whatsapp import trigger_whatsapp_event, SendResult as RealSendResult

    fake_result = RealSendResult(
        success=True, phone="917505242216", message_id="msg_v2",
        http_status=200, raw_response={}
    )
    db = FakeDB(
        users=[_user_doc(authkey_api_key=OWN_KEY)],
        event_map=[_event_map(USER_ID)],
        var_map=[_var_map(USER_ID)],
    )

    with patch("core.whatsapp.send_single_message", new_callable=AsyncMock, return_value=fake_result):
        result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is not None, "V-2: should send when own key exists"
    assert result.success is True


# ════════════════════════════════════════════════════════════════════
# V-6: points_earned, NO own key, toggle ON, env key set
#   → NO send (MyGenie never used for non-invoice events) — UNCHANGED
#   Must PASS on current code.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v6_points_earned_no_own_key_mygenie_never_used():
    """V-6: no own key + non-invoice event → no send, even if env key exists.
    On CURRENT code: no own key → returns None (unchanged).
    """
    from core.whatsapp import trigger_whatsapp_event

    db = FakeDB(
        users=[_user_doc(authkey_api_key=None, invoice_whatsapp_enabled=True)],
        event_map=[_event_map(USER_ID, event_key="points_earned")],
        var_map=[_var_map(USER_ID)],
    )

    with patch.dict(os.environ, {"MYGENIE_AUTHKEY_API_KEY": DUMMY_MYGENIE_KEY}):
        result = await trigger_whatsapp_event(db, USER_ID, "points_earned", CUSTOMER, EVENT_DATA)

    assert result is None, "V-6: MyGenie channel must NEVER be used for non-invoice events"


# ════════════════════════════════════════════════════════════════════
# V-7: points_earned, own key → sent via own key — UNCHANGED BEHAVIOUR
#   Must PASS on current code.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v7_points_earned_own_key():
    """V-7: own key + non-invoice event → sent via own key (unchanged).
    On CURRENT code: own key present → sends normally.
    """
    from core.whatsapp import trigger_whatsapp_event, SendResult as RealSendResult

    fake_result = RealSendResult(
        success=True, phone="917505242216", message_id="msg_v7",
        http_status=200, raw_response={}
    )
    db = FakeDB(
        users=[_user_doc(authkey_api_key=OWN_KEY)],
        event_map=[_event_map(USER_ID, event_key="points_earned")],
        var_map=[_var_map(USER_ID)],
    )

    with patch("core.whatsapp.send_single_message", new_callable=AsyncMock, return_value=fake_result):
        result = await trigger_whatsapp_event(db, USER_ID, "points_earned", CUSTOMER, EVENT_DATA)

    assert result is not None, "V-7: should send when own key exists"
    assert result.success is True


# ════════════════════════════════════════════════════════════════════
# V-1: send_bill, toggle OFF, own key → NO send
#   PASSES only after E-1 (current code ignores toggle).
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v1_send_bill_toggle_off_own_key():
    """V-1: toggle OFF + own key → no send, no log."""
    from core.whatsapp import trigger_whatsapp_event

    db = FakeDB(
        users=[_user_doc(authkey_api_key=OWN_KEY, invoice_whatsapp_enabled=False)],
        event_map=[_event_map(USER_ID)],
        var_map=[_var_map(USER_ID)],
    )

    result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)
    assert result is None, "V-1: toggle OFF must suppress send even with own key"


# ════════════════════════════════════════════════════════════════════
# V-3: send_bill, toggle ON, own key → sent via own key
#   PASSES only after E-1.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v3_send_bill_toggle_on_own_key():
    """V-3: toggle ON + own key → sent via own key."""
    from core.whatsapp import trigger_whatsapp_event, SendResult as RealSendResult

    fake_result = RealSendResult(
        success=True, phone="917505242216", message_id="msg_v3",
        http_status=200, raw_response={}
    )
    db = FakeDB(
        users=[_user_doc(authkey_api_key=OWN_KEY, invoice_whatsapp_enabled=True)],
        event_map=[_event_map(USER_ID)],
        var_map=[_var_map(USER_ID)],
    )

    with patch("core.whatsapp.send_single_message", new_callable=AsyncMock, return_value=fake_result) as mock_send:
        result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is not None, "V-3: should send when toggle ON + own key"
    assert result.success is True


# ════════════════════════════════════════════════════════════════════
# V-4: send_bill, toggle MISSING, NO own key (D1 → OFF) → NO send
#   PASSES only after E-1.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v4_send_bill_toggle_missing_no_own_key():
    """V-4: no own key + no toggle (D1 → OFF) → no send."""
    from core.whatsapp import trigger_whatsapp_event

    db = FakeDB(
        users=[_user_doc(authkey_api_key=None)],  # no toggle field, no key
    )

    with patch.dict(os.environ, {"MYGENIE_AUTHKEY_API_KEY": DUMMY_MYGENIE_KEY}):
        result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is None, "V-4: D1 missing toggle + no own key → OFF → no send"


# ════════════════════════════════════════════════════════════════════
# V-5: send_bill, toggle ON, NO own key, env key, platform-default row
#   → sent via MyGenie key, platform mapping, send_channel=mygenie
#   PASSES only after E-1..E-4.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v5_send_bill_mygenie_fallback():
    """V-5: toggle ON + no own key + env key + platform-default → MyGenie send."""
    from core.whatsapp import trigger_whatsapp_event, SendResult as RealSendResult

    fake_result = RealSendResult(
        success=True, phone="917505242216", message_id="msg_v5",
        http_status=200, raw_response={}
    )
    db = FakeDB(
        users=[_user_doc(authkey_api_key=None, invoice_whatsapp_enabled=True)],
        event_map=[_event_map(PLATFORM_DEFAULT_UID)],  # platform-default row
        var_map=[_var_map(PLATFORM_DEFAULT_UID)],
    )

    with patch.dict(os.environ, {"MYGENIE_AUTHKEY_API_KEY": DUMMY_MYGENIE_KEY}):
        with patch("core.whatsapp.send_single_message", new_callable=AsyncMock, return_value=fake_result) as mock_send:
            result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is not None, "V-5: should send via MyGenie when toggle ON + no own key + env key"
    assert result.success is True
    # Verify the MyGenie key was used (not the restaurant's)
    call_args = mock_send.call_args
    assert call_args[0][0] == DUMMY_MYGENIE_KEY, "V-5: must use MyGenie env key, not restaurant key"


# ════════════════════════════════════════════════════════════════════
# V-8: send_bill, toggle ON, NO own key, NO env key → NO send
#   PASSES only after E-1.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v8_send_bill_no_own_key_no_env_key():
    """V-8: toggle ON + no own key + no env key → no send."""
    from core.whatsapp import trigger_whatsapp_event

    db = FakeDB(
        users=[_user_doc(authkey_api_key=None, invoice_whatsapp_enabled=True)],
    )

    # Ensure MYGENIE_AUTHKEY_API_KEY is NOT set
    env = os.environ.copy()
    env.pop("MYGENIE_AUTHKEY_API_KEY", None)
    with patch.dict(os.environ, env, clear=True):
        result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is None, "V-8: no key anywhere → no send"


# ════════════════════════════════════════════════════════════════════
# V-9: send_bill, toggle ON, NO own key, env key, NO platform-default row
#   → NO send (template not found)
#   PASSES only after E-1..E-4.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v9_send_bill_mygenie_no_platform_row():
    """V-9: toggle ON + no own key + env key but no platform-default template → no send."""
    from core.whatsapp import trigger_whatsapp_event

    db = FakeDB(
        users=[_user_doc(authkey_api_key=None, invoice_whatsapp_enabled=True)],
        # NO platform-default event_map or var_map
    )

    with patch.dict(os.environ, {"MYGENIE_AUTHKEY_API_KEY": DUMMY_MYGENIE_KEY}):
        result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is None, "V-9: no platform-default template → no send"


# ════════════════════════════════════════════════════════════════════
# V-12: MyGenie send body uses restaurant_name from restaurant's own record
#   PASSES only after E-4.
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_v12_mygenie_send_uses_restaurant_brand():
    """V-12: MyGenie send should use the restaurant's own name/links in the message."""
    from core.whatsapp import trigger_whatsapp_event, SendResult as RealSendResult

    fake_result = RealSendResult(
        success=True, phone="917505242216", message_id="msg_v12",
        http_status=200, raw_response={}
    )
    db = FakeDB(
        users=[_user_doc(authkey_api_key=None, invoice_whatsapp_enabled=True)],
        event_map=[_event_map(PLATFORM_DEFAULT_UID)],
        var_map=[_var_map(PLATFORM_DEFAULT_UID)],
    )

    with patch.dict(os.environ, {"MYGENIE_AUTHKEY_API_KEY": DUMMY_MYGENIE_KEY}):
        with patch("core.whatsapp.send_single_message", new_callable=AsyncMock, return_value=fake_result) as mock_send:
            result = await trigger_whatsapp_event(db, USER_ID, "send_bill", CUSTOMER, EVENT_DATA)

    assert result is not None, "V-12: should send"
    # Check that the WhatsApp message body contains restaurant_name
    call_args = mock_send.call_args
    wa_msg = call_args[0][1]  # second positional arg = WhatsAppMessage
    body = wa_msg.body_values
    # restaurant_name should appear in body values
    has_restaurant_name = any("Krunch N Grill" in str(v) for v in body.values())
    assert has_restaurant_name, "V-12: message body must contain the restaurant's own name"
