import base64
import binascii
import hashlib
import os
import re
import secrets
import struct
import tempfile
from pathlib import Path
from sqlalchemy import asc, select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import AuthorizedSshKey, SystemSetting
from app.security.crypto import decrypt_secret, encrypt_secret

ALLOWED_KEY_TYPES = {
    "ssh-ed25519",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "ssh-rsa",
}
SAFE_LABEL_RE = re.compile(r"[^\w\s._@-]+", re.UNICODE)
SAFE_COMMENT_RE = re.compile(r"[^A-Za-z0-9._@-]+")
BRIDGE_SECRET_SETTING_KEY = "bridge_shared_secret"


def parse_and_validate_openssh_pubkey(raw_key: str, custom_label: str = "") -> tuple[str, str, str, str]:
    line = (raw_key or "").strip()
    if not line or "\n" in line or "\r" in line:
        raise ValueError("La llave pública debe ser una sola línea en formato OpenSSH (ej. ssh-ed25519 AAAA...).")

    parts = line.split()
    if len(parts) < 2:
        raise ValueError("Formato de llave pública incompleto.")

    key_type, key_b64 = parts[0].strip(), parts[1].strip()
    if key_type not in ALLOWED_KEY_TYPES:
        raise ValueError(f"Tipo de llave no permitido ('{key_type}'). Usa ssh-ed25519, ecdsa o ssh-rsa.")

    try:
        decoded = base64.b64decode(key_b64.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError) as exc:
        raise ValueError("El cuerpo Base64 de la llave pública es inválido.") from exc

    if len(decoded) < 20:
        raise ValueError("La llave pública decodificada es demasiado corta.")

    header_len = struct.unpack(">I", decoded[:4])[0]
    if 4 + header_len > len(decoded):
        raise ValueError("Estructura binaria OpenSSH corrupta.")
    embedded_type = decoded[4 : 4 + header_len].decode("ascii", errors="replace")
    if embedded_type != key_type:
        raise ValueError("El encabezado interno de la llave no coincide con el tipo declarado.")

    fp_b64 = base64.b64encode(hashlib.sha256(decoded).digest()).decode("ascii").rstrip("=")
    fingerprint = f"SHA256:{fp_b64}"

    fallback_comment = parts[2] if len(parts) >= 3 else "workstation"
    raw_label = re.sub(r"\s+", " ", (custom_label.strip() or fallback_comment))
    clean_label = SAFE_LABEL_RE.sub("", raw_label).strip()[:80] or "workstation"
    return key_type, key_b64, fingerprint, clean_label


def sync_authorized_keys_file(db: Session) -> str:
    target_path = Path(get_settings().authorized_keys_path)
    target_dir = target_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(target_dir, 0o700)
    except OSError:
        pass

    rows = db.execute(select(AuthorizedSshKey).order_by(asc(AuthorizedSshKey.created_at))).scalars().all()
    lines = []
    for row in rows:
        restrictions = 'command="/bin/false",no-pty,no-agent-forwarding,no-X11-forwarding,no-user-rc'
        safe_comment = SAFE_COMMENT_RE.sub("-", row.label).strip("-") or "workstation"
        lines.append(f"{restrictions} {row.key_type} {row.key_body} {safe_comment}")

    payload = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(dir=str(target_dir), prefix=".auth_keys_")
    try:
        os.write(fd, payload)
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    os.replace(tmp_name, target_path)
    return str(target_path)


def get_or_create_bridge_secret(db: Session) -> str:
    env_secret = get_settings().bridge_shared_secret.strip()
    row = db.execute(select(SystemSetting).where(SystemSetting.key == BRIDGE_SECRET_SETTING_KEY).limit(1)).scalars().first()
    if row:
        try:
            return decrypt_secret(row.value_encrypted)
        except Exception:
            pass
    initial_secret = env_secret if len(env_secret) >= 32 else secrets.token_hex(32)
    if row:
        row.value_encrypted = encrypt_secret(initial_secret)
    else:
        db.add(SystemSetting(key=BRIDGE_SECRET_SETTING_KEY, value_encrypted=encrypt_secret(initial_secret)))
    db.commit()
    return initial_secret


def rotate_bridge_secret(db: Session) -> str:
    fresh = secrets.token_hex(32)
    row = db.execute(select(SystemSetting).where(SystemSetting.key == BRIDGE_SECRET_SETTING_KEY).limit(1)).scalars().first()
    if row:
        row.value_encrypted = encrypt_secret(fresh)
    else:
        db.add(SystemSetting(key=BRIDGE_SECRET_SETTING_KEY, value_encrypted=encrypt_secret(fresh)))
    db.commit()
    return fresh
