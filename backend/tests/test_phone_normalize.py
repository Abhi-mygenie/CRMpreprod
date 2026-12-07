import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from core.phone import normalize_phone, phone_match, classify_phone_type


@pytest.mark.parametrize("raw,cc_in,exp", [
    ("9876543210", None, ("9876543210", "+91", "ok")),
    ("+91 98765 43210", None, ("9876543210", "+91", "fixed")),
    ("09876543210", None, ("9876543210", "+91", "fixed")),
    ("919876543210", None, ("9876543210", "+91", "fixed")),
    ("98387 77712", None, ("9838777712", "+91", "fixed")),
    ("+61 404668073", None, ("404668073", "+61", "fixed")),
    ("404668073", "+61", ("404668073", "+61", "ok")),
    ("0000000000", None, ("0000000000", "+91", "invalid")),
    ("123456789", None, ("123456789", "+91", "invalid")),
    ("", None, ("", "+91", "invalid")),
    ("1234567890", None, ("1234567890", "+91", "ok")),  # CR-126: was invalid, now accepted as landline
    ("9876543210", "91", ("9876543210", "91", "invalid")),
    # CR-126: Indian landlines
    ("01772654157", None, ("1772654157", "+91", "fixed")),
    ("1772804848", "+91", ("1772804848", "+91", "ok")),
    ("01124567890", None, ("1124567890", "+91", "fixed")),
    ("02226543210", None, ("2226543210", "+91", "fixed")),
    ("1111111111", None, ("1111111111", "+91", "invalid")),
    ("985750000", None, ("985750000", "+91", "invalid")),
    ("+44 7911123456", None, ("7911123456", "+44", "fixed")),
])
def test_normalize(raw, cc_in, exp):
    assert normalize_phone(raw, cc_in) == exp


def test_classify_phone_type():  # CR-126
    assert classify_phone_type("9876543210", "+91") == "mobile"
    assert classify_phone_type("1772654157", "+91") == "landline"
    assert classify_phone_type("1124567890", "+91") == "landline"
    assert classify_phone_type("7911123456", "+44") == "mobile"
    assert classify_phone_type("1111111111", "+91") == "mobile"


def test_phone_match_key():
    # CR-100: +91 uses $in tolerance for legacy null/"" country_code docs
    assert phone_match("u1", "9876543210", "+91") == {"user_id": "u1", "phone": "9876543210", "country_code": {"$in": ["+91", None, ""]}}
    # CR-124: non-India uses exact match
    assert phone_match("u1", "7911123456", "+44") == {"user_id": "u1", "phone": "7911123456", "country_code": "+44"}
