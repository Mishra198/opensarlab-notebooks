"""Encrypted local credential store.

The app asks the user for every credential it needs through the Settings page
and keeps them on this machine only. Secrets are encrypted at rest with a
Fernet key stored beside the store (0600 permissions). This protects against
casual reads and accidental backups of the store file alone; anyone with full
access to this machine account can still decrypt, so the host machine remains
the security boundary. Secrets are never returned to the browser once saved.
"""

import json
import os
import stat
import threading
from pathlib import Path

from cryptography.fernet import Fernet

from .config import geosar_home


class CredentialStore:
    def __init__(self, home: Path | None = None):
        self._home = home or geosar_home()
        self._store_path = self._home / "credentials.enc"
        self._key_path = self._home / "credentials.key"
        self._lock = threading.Lock()
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        if self._key_path.exists():
            return self._key_path.read_bytes()
        key = Fernet.generate_key()
        self._key_path.write_bytes(key)
        os.chmod(self._key_path, stat.S_IRUSR | stat.S_IWUSR)
        return key

    def _read_all(self) -> dict:
        if not self._store_path.exists():
            return {}
        raw = self._fernet.decrypt(self._store_path.read_bytes())
        return json.loads(raw)

    def _write_all(self, data: dict) -> None:
        blob = self._fernet.encrypt(json.dumps(data).encode())
        self._store_path.write_bytes(blob)
        os.chmod(self._store_path, stat.S_IRUSR | stat.S_IWUSR)

    def set(self, provider: str, fields: dict) -> None:
        clean = {k: v for k, v in fields.items() if v not in (None, "")}
        with self._lock:
            data = self._read_all()
            data.setdefault(provider, {}).update(clean)
            self._write_all(data)

    def get(self, provider: str) -> dict | None:
        with self._lock:
            return self._read_all().get(provider)

    def delete(self, provider: str) -> None:
        with self._lock:
            data = self._read_all()
            data.pop(provider, None)
            self._write_all(data)

    def configured_providers(self) -> list[str]:
        with self._lock:
            return sorted(self._read_all().keys())
