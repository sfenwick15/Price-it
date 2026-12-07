"""Price It — passwords and signed session cookies.

Passwords: PBKDF2-HMAC-SHA256, 200,000 iterations, per-user salt.
Sessions: a cookie holding user_id + expiry, HMAC-signed with the
SECRET_KEY env var. No password is ever stored in plain text, and no
session is trusted without a valid signature.
"""

import hashlib
import hmac
import os
import secrets
import time

SESSION_MAX_AGE = 30 * 24 * 3600  # 30 days


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return f"pbkdf2_sha256$200000${salt}${digest}"


def check_password(password, stored):
    try:
        _, _, salt, digest = stored.split("$")
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return hmac.compare_digest(candidate, digest)


def _secret():
    return os.environ.get("SECRET_KEY", "dev-only-change-me").encode("utf-8")


def make_session_cookie(user_id):
    expiry = int(time.time()) + SESSION_MAX_AGE
    payload = f"{user_id}.{expiry}"
    sig = hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def read_session_cookie(cookie_value):
    """Return the user_id if the cookie is valid and unexpired, else None."""
    if not cookie_value:
        return None
    try:
        user_id, expiry, sig = cookie_value.split(".")
        payload = f"{user_id}.{expiry}"
        expected = hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        if int(expiry) < int(time.time()):
            return None
        return int(user_id)
    except (ValueError, TypeError):
        return None


def new_csrf_token():
    return secrets.token_hex(16)
