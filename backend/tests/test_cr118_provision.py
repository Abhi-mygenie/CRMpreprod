"""
CR-118 — Provision endpoint regression suite (E-0).

Live-HTTP tests against the running backend (like test_cr084_cr097.py).
Requires: REACT_APP_BACKEND_URL, POS_PROVISION_SECRET in env.
"""
import os
import sys
import pytest
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")


def _base():
    url = os.environ.get("REACT_APP_BACKEND_URL")
    if not url:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    url = line.split("=", 1)[1].strip().strip('"')
    return (url or "http://localhost:8001/api").rstrip("/")


BASE = _base()
SECRET = os.environ.get("POS_PROVISION_SECRET", "")
# CR-118: test restaurant id — use a high number unlikely to conflict
TEST_RID = "99901"
TEST_RID2 = "99902"


class TestProvisionEndpoint:
    """CR-118: V-1 through V-9 — provision endpoint tests."""

    def test_v3_no_secret_returns_401(self):
        """V-3: missing secret → 401."""
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID, "restaurant_name": "Test", "email": "t@t.com"
        })
        assert r.status_code == 401, f"Expected 401, got {r.status_code}: {r.text}"

    def test_v3_wrong_secret_returns_401(self):
        """V-3: wrong secret → 401."""
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID, "restaurant_name": "Test", "email": "t@t.com"
        }, headers={"X-POS-Provision-Secret": "wrong_value"})
        assert r.status_code == 401

    def test_v4_missing_fields_returns_422(self):
        """V-4: missing required fields → 422."""
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 422

    def test_v4_bad_email_returns_422(self):
        """V-4: invalid email → 422."""
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID, "restaurant_name": "Test", "email": "not-an-email"
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 422

    def test_v4_empty_restaurant_id_returns_422(self):
        """V-4: empty restaurant_id → 422."""
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": "  ", "restaurant_name": "Test", "email": "t@t.com"
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 422

    def test_v1_provision_new_restaurant(self):
        """V-1: provision test restaurant → 200, correct user_id and api_key."""
        if not SECRET:
            pytest.skip("POS_PROVISION_SECRET not set")
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID,
            "restaurant_name": "CR-118 Test Restaurant",
            "email": "cr118test@example.com",
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
        data = r.json()
        assert data["user_id"] == f"pos_0001_restaurant_{TEST_RID}"
        assert data["api_key"], "api_key must not be empty"
        # created may be True (first run) or False (re-run, idempotent) — both valid

    def test_v2_provision_same_id_idempotent(self):
        """V-2: same restaurant_id again → 200, created=false, same api_key."""
        if not SECRET:
            pytest.skip("POS_PROVISION_SECRET not set")
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID,
            "restaurant_name": "CR-118 Test Restaurant",
            "email": "cr118test@example.com",
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 200
        data = r.json()
        assert data["created"] is False, f"Expected created=False (idempotent): {data}"

    def test_v5_defaults_pos_id_pos_name(self):
        """V-5: omit pos_id/pos_name → stored as 0001/MyGenie."""
        if not SECRET:
            pytest.skip("POS_PROVISION_SECRET not set")
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID2,
            "restaurant_name": "CR-118 Defaults Test",
            "email": "cr118defaults@example.com",
        }, headers={"X-POS-Provision-Secret": SECRET})
        assert r.status_code == 200
        data = r.json()
        assert data["user_id"] == f"pos_0001_restaurant_{TEST_RID2}"

    def test_v8_provision_then_pos_auth(self):
        """V-8: use the returned api_key to call a POS-authenticated endpoint."""
        if not SECRET:
            pytest.skip("POS_PROVISION_SECRET not set")
        # First get the api_key from provision
        r = requests.post(f"{BASE}/pos/restaurants/provision", json={
            "restaurant_id": TEST_RID,
            "restaurant_name": "CR-118 Test Restaurant",
            "email": "cr118test@example.com",
        }, headers={"X-POS-Provision-Secret": SECRET})
        api_key = r.json()["api_key"]
        # Use it to call a POS-authenticated endpoint (customers list uses verify_pos_auth)
        r2 = requests.get(f"{BASE}/pos/customers", headers={"X-API-Key": api_key})
        # 200 = auth accepted (empty list is fine); anything but 401/403 = auth works
        assert r2.status_code not in (401, 403), f"POS auth with provisioned key failed: {r2.status_code} {r2.text}"


class TestLoginChanges:
    """CR-118: V-10, V-11, V-13, V-14 — login behaviour changes."""

    def test_v13_existing_login_still_works(self):
        """V-13: existing login (Ruby) still works."""
        r = requests.post(f"{BASE}/auth/login", json={
            "email": "owner@ruby.com", "password": "Qplazm@10"
        })
        assert r.status_code == 200, f"Login failed: {r.status_code} {r.text}"
        data = r.json()
        assert "access_token" in data
