"""
conftest.py — session-scoped login fixture for synthetic QA suite.
If mygenie-login fails (e.g. preprod.mygenie.online down), all tests that
depend on `crm_session` skip automatically instead of cascading 12 failures.
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001").rstrip("/")
RUBY_EMAIL = os.environ.get("TEST_RUBY_EMAIL", "owner@ruby.com")
RUBY_PASSWORD = os.environ.get("TEST_RUBY_PASSWORD", "Qplazm@10")


@pytest.fixture(scope="session")
def crm_session():
    """
    Returns {token, api_key, user_id} for Ruby ZAP.
    Skips all dependant tests if mygenie-login fails (preprod down / creds wrong).
    """
    try:
        r = requests.post(
            f"{BASE_URL}/api/auth/mygenie-login",
            json={"email": RUBY_EMAIL, "password": RUBY_PASSWORD},
            timeout=15,
        )
    except requests.exceptions.RequestException as exc:
        pytest.skip(f"mygenie-login network error — preprod unreachable: {exc}")

    if r.status_code != 200:
        pytest.skip(
            f"mygenie-login returned {r.status_code} — preprod may be down. "
            f"Response: {r.text[:200]}"
        )

    body = r.json()
    return {
        "token": body["access_token"],
        "api_key": body["pos_config"]["api_key"],
        "user_id": body["user"]["id"],
        "restaurant_name": body["user"]["restaurant_name"],
    }
