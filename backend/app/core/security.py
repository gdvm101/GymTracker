import base64
import binascii
import hashlib
import hmac
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from app.core.errors import DomainError


COOKIE_NAME = "gym_session"
hasher = PasswordHasher(type=Type.ID)


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(encoded: str, password: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except VerifyMismatchError:
        return False


# Unknown addresses go through the same password verification as known users.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def encode_token(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_session_token(value: str | None) -> bytes:
    if not value or len(value) != 43 or not value.isascii():
        raise DomainError("UNAUTHENTICATED")
    try:
        raw = base64.b64decode(value + "=", altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        raise DomainError("UNAUTHENTICATED") from None
    if len(raw) != 32 or encode_token(raw) != value:
        raise DomainError("UNAUTHENTICATED")
    return raw


def hash_session_token(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def make_csrf(raw: bytes, session_id: int) -> str:
    message = f"gymtracker-csrf:{session_id}".encode("ascii")
    return encode_token(hmac.digest(raw, message, "sha256"))


def verify_csrf(raw: bytes, session_id: int, supplied: str | None) -> bool:
    return bool(supplied and supplied.isascii() and hmac.compare_digest(make_csrf(raw, session_id), supplied))
