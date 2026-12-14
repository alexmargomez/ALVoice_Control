import base64
import hashlib
import hmac
import json
import secrets
import time
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet
from app.config import get_settings

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _password_hasher.check_needs_rehash(password_hash)


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def sha256_hex(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def _build_fernet() -> Fernet:
    settings = get_settings()
    if settings.totp_encryption_key.strip():
        key_bytes = settings.totp_encryption_key.strip().encode("utf-8")
    else:
        digest = hashlib.sha256(settings.app_secret_key.encode("utf-8")).digest()
        key_bytes = base64.urlsafe_b64encode(digest)
    return Fernet(key_bytes)


def encrypt_secret(plain_secret: str) -> str:
    return _build_fernet().encrypt(plain_secret.encode("utf-8")).decode("utf-8")


def decrypt_secret(encrypted_secret: str) -> str:
    return _build_fernet().decrypt(encrypted_secret.encode("utf-8")).decode("utf-8")


def create_signed_challenge(payload: dict, ttl_seconds: int) -> str:
    settings = get_settings()
    envelope = {"data": payload, "exp": int(time.time()) + ttl_seconds}
    encoded = base64.urlsafe_b64encode(json.dumps(envelope, separators=(",", ":")).encode("utf-8")).decode("utf-8")
    sig = hmac.new(settings.app_secret_key.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def verify_signed_challenge(token: str) -> dict | None:
    if "." not in token:
        return None
    encoded, provided_sig = token.rsplit(".", 1)
    settings = get_settings()
    expected_sig = hmac.new(settings.app_secret_key.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    try:
        envelope = json.loads(base64.urlsafe_b64decode(encoded.encode("utf-8")).decode("utf-8"))
    except Exception:
        return None
    if int(envelope.get("exp", 0)) < int(time.time()):
        return None
    return envelope.get("data")


def sign_bridge_request(method: str, path: str, body_bytes: bytes, shared_secret: str, timestamp: str | None = None) -> tuple[str, str]:
    ts = timestamp or str(int(time.time()))
    body_digest = hashlib.sha256(body_bytes).hexdigest()
    canonical = f"{ts}\n{method.upper()}\n{path}\n{body_digest}".encode("utf-8")
    signature = hmac.new(shared_secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return ts, signature


def verify_bridge_signature(
    method: str,
    path: str,
    body_bytes: bytes,
    shared_secret: str,
    timestamp: str,
    signature: str,
    max_skew_seconds: int = 60,
) -> bool:
    try:
        ts_int = int(timestamp)
    except (TypeError, ValueError):
        return False
    if abs(int(time.time()) - ts_int) > max_skew_seconds:
        return False
    _, expected = sign_bridge_request(method, path, body_bytes, shared_secret, timestamp=timestamp)
    return hmac.compare_digest(signature, expected)
