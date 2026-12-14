import base64
import hashlib
import hmac
import io
import secrets
import struct
import time
import urllib.parse
import qrcode


def generate_totp_secret() -> str:
    # 20 bytes (160 bits) RFC 4226 / RFC 6238 recommended secret length
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_at(secret_b32: str, counter: int, digits: int = 6) -> str:
    padded = secret_b32.upper().strip().replace(" ", "")
    rem = len(padded) % 8
    if rem:
        padded += "=" * (8 - rem)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code_int).zfill(digits)


def generate_current_totp(secret_b32: str, interval: int = 30, timestamp: int | None = None) -> str:
    now = int(time.time()) if timestamp is None else timestamp
    return _totp_at(secret_b32, now // interval)


def verify_totp_code(secret_b32: str, code: str, interval: int = 30, valid_window: int = 1, timestamp: int | None = None) -> bool:
    normalized = (code or "").strip().replace(" ", "")
    if not normalized.isdigit() or len(normalized) != 6:
        return False
    now = int(time.time()) if timestamp is None else timestamp
    base_counter = now // interval
    matched = False
    for delta in range(-valid_window, valid_window + 1):
        candidate = _totp_at(secret_b32, base_counter + delta)
        if hmac.compare_digest(candidate, normalized):
            matched = True
    return matched


def build_provisioning_uri(secret_b32: str, username: str, issuer: str) -> str:
    label = urllib.parse.quote(f"{issuer}:{username}")
    params = urllib.parse.urlencode({"secret": secret_b32, "issuer": issuer, "algorithm": "SHA1", "digits": "6", "period": "30"})
    return f"otpauth://totp/{label}?{params}"


def render_qr_data_url(uri: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"
