"""Password-protected Config Backup & Restore (.mahsabak / .json)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from mahsa.models import (
    AppSettings,
    RoutingConfig,
    ServerProfile,
    SubscriptionItem,
    WarpProfile,
)
from mahsa.storage import StorageManager

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_CRYPTO = True
except ImportError:  # pragma: no cover
    HAS_CRYPTO = False


BACKUP_FORMAT = "mahsang-backup-v1"
PBKDF2_ITERATIONS = 200_000


class BackupError(Exception):
    """Raised when backup export or restore fails (e.g. wrong password or invalid file)."""


def _derive_key(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=32)


def build_backup_payload(storage: StorageManager) -> dict[str, Any]:
    return {
        "format": BACKUP_FORMAT,
        "created_at": int(time.time()),
        "servers": [s.to_dict() for s in storage.servers],
        "subscriptions": [s.to_dict() for s in storage.subscriptions],
        "settings": storage.settings.to_dict(),
        "routing": storage.routing.to_dict(),
        "warp": storage.warp.to_dict(),
    }


def export_backup(storage: StorageManager, output_path: Path | str, password: str = "") -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = build_backup_payload(storage)

    if password:
        if not HAS_CRYPTO:
            raise BackupError("cryptography package is required for password-encrypted backups.")
        salt = os.urandom(16)
        nonce = os.urandom(12)
        key = _derive_key(password, salt)
        plaintext = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ciphertext = AESGCM(key).encrypt(nonce, plaintext, BACKUP_FORMAT.encode("ascii"))
        envelope = {
            "format": BACKUP_FORMAT,
            "encrypted": True,
            "kdf": "pbkdf2-hmac-sha256",
            "iterations": PBKDF2_ITERATIONS,
            "salt": base64.b64encode(salt).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        }
    else:
        envelope = {
            "format": BACKUP_FORMAT,
            "encrypted": False,
            "payload": payload,
        }

    with open(out, "w", encoding="utf-8") as fh:
        json.dump(envelope, fh, ensure_ascii=False, indent=2)
    return out


def inspect_backup(input_path: Path | str) -> dict[str, Any]:
    path = Path(input_path)
    if not path.exists():
        raise BackupError(f"Backup file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"Invalid backup JSON: {exc}") from exc

    if not isinstance(data, dict) or data.get("format") != BACKUP_FORMAT:
        raise BackupError("Unsupported or corrupted MahsaNG backup file.")
    return data


def restore_backup(
    storage: StorageManager,
    input_path: Path | str,
    password: str = "",
    *,
    merge: bool = False,
) -> dict[str, int]:
    envelope = inspect_backup(input_path)
    if envelope.get("encrypted"):
        if not password:
            raise BackupError("This backup is password-protected. Please enter the password.")
        if not HAS_CRYPTO:
            raise BackupError("cryptography package is required to decrypt backups.")
        try:
            salt = base64.b64decode(envelope["salt"])
            nonce = base64.b64decode(envelope["nonce"])
            ciphertext = base64.b64decode(envelope["ciphertext"])
            key = _derive_key(password, salt)
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, BACKUP_FORMAT.encode("ascii"))
            payload = json.loads(plaintext.decode("utf-8"))
        except Exception as exc:
            raise BackupError("Decryption failed: incorrect password or corrupted backup.") from exc
    else:
        payload = envelope.get("payload")
        if not isinstance(payload, dict):
            raise BackupError("Backup payload missing.")

    restored_servers = [ServerProfile.from_dict(s) for s in payload.get("servers", []) if isinstance(s, dict)]
    restored_subs = [SubscriptionItem.from_dict(s) for s in payload.get("subscriptions", []) if isinstance(s, dict)]

    if merge:
        existing_keys = {s.dedupe_key() for s in storage.servers}
        for s in restored_servers:
            if s.dedupe_key() not in existing_keys:
                storage.servers.append(s)
                existing_keys.add(s.dedupe_key())
        existing_sub_urls = {s.url for s in storage.subscriptions}
        for sub in restored_subs:
            if sub.url not in existing_sub_urls:
                storage.subscriptions.append(sub)
                existing_sub_urls.add(sub.url)
    else:
        storage.servers = restored_servers
        storage.subscriptions = restored_subs
        if payload.get("settings"):
            storage.settings = AppSettings.from_dict(payload["settings"])
        if payload.get("routing"):
            storage.routing = RoutingConfig.from_dict(payload["routing"])
        if payload.get("warp"):
            storage.warp = WarpProfile.from_dict(payload["warp"])

    storage.save_all()
    return {
        "servers": len(restored_servers),
        "subscriptions": len(restored_subs),
    }
