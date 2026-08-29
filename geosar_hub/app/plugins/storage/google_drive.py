"""Google Drive storage backend (plain REST, no Google SDK needed).

The user creates a free OAuth "Desktop app" client in Google Cloud Console
(Drive API enabled) and pastes its client ID and secret into Settings. The
Connect button then runs the standard authorization-code flow with a
localhost redirect back into this server; tokens are cached locally and
refreshed automatically. Scope is drive.file: the app can only see files it
uploaded itself.

API references:
  https://developers.google.com/identity/protocols/oauth2/native-app
  https://developers.google.com/drive/api/guides/manage-uploads
"""

import json
import time
import urllib.parse
from pathlib import Path

import requests

from app.core.config import tokens_dir
from app.core.registry import CredentialRequirement, PluginInfo

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable"
SCOPE = "https://www.googleapis.com/auth/drive.file"

GDRIVE_REQ = CredentialRequirement(
    provider="google_drive",
    title="Google Drive",
    signup_url="https://console.cloud.google.com/apis/credentials",
    help_text=("Create an OAuth client (type: Desktop app) in Google Cloud Console "
               "with the Drive API enabled, paste its ID and secret here, then "
               "press Connect to authorize."),
    fields=[
        {"key": "client_id", "label": "OAuth client ID", "secret": False},
        {"key": "client_secret", "label": "OAuth client secret", "secret": True},
    ],
)

_token_path = lambda: tokens_dir() / "google_drive.json"


def build_auth_url(client_id: str, redirect_uri: str, state: str) -> str:
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri,
        "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
    })


def exchange_code(code: str, client_id: str, client_secret: str, redirect_uri: str) -> None:
    resp = requests.post(TOKEN_URL, data={
        "code": code, "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    }, timeout=30)
    resp.raise_for_status()
    tok = resp.json()
    tok["obtained_at"] = time.time()
    _token_path().write_text(json.dumps(tok))


def _access_token(credentials) -> str:
    path = _token_path()
    if not path.exists():
        raise PermissionError("Google Drive is not connected yet. Use Settings → Connect.")
    tok = json.loads(path.read_text())
    if time.time() - tok.get("obtained_at", 0) > tok.get("expires_in", 3600) - 120:
        creds = credentials.get("google_drive") or {}
        resp = requests.post(TOKEN_URL, data={
            "refresh_token": tok["refresh_token"],
            "client_id": creds.get("client_id"),
            "client_secret": creds.get("client_secret"),
            "grant_type": "refresh_token",
        }, timeout=30)
        resp.raise_for_status()
        fresh = resp.json()
        tok.update(fresh)
        tok["obtained_at"] = time.time()
        path.write_text(json.dumps(tok))
    return tok["access_token"]


def is_connected() -> bool:
    return _token_path().exists()


def _ensure_folder(name: str, token: str, parent: str | None = None) -> str:
    q = f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent:
        q += f" and '{parent}' in parents"
    resp = requests.get(FILES_URL, params={"q": q, "fields": "files(id)"},
                        headers={"Authorization": f"Bearer {token}"}, timeout=30)
    resp.raise_for_status()
    files = resp.json().get("files", [])
    if files:
        return files[0]["id"]
    meta = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
    if parent:
        meta["parents"] = [parent]
    resp = requests.post(FILES_URL, json=meta,
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
    resp.raise_for_status()
    return resp.json()["id"]


class GoogleDriveStorage:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="google_drive",
            name="Google Drive",
            kind="storage",
            phase=2,
            description="Push downloaded data to a GeoSAR folder in Google Drive.",
            credential_requirements=[GDRIVE_REQ],
        )

    def upload(self, local_path: Path, remote_folder: str, credentials, progress) -> str:
        token = _access_token(credentials)
        root = _ensure_folder("GeoSAR", token)
        folder = _ensure_folder(remote_folder, token, parent=root) if remote_folder else root

        size = local_path.stat().st_size
        start = requests.post(
            UPLOAD_URL,
            headers={"Authorization": f"Bearer {token}",
                     "X-Upload-Content-Length": str(size)},
            json={"name": local_path.name, "parents": [folder]}, timeout=30)
        start.raise_for_status()
        session_url = start.headers["Location"]

        chunk_size = 16 * 1024 * 1024  # multiple of 256 KiB, per Drive docs
        sent = 0
        with open(local_path, "rb") as fh:
            while sent < size:
                chunk = fh.read(chunk_size)
                end = sent + len(chunk) - 1
                resp = requests.put(session_url, data=chunk, headers={
                    "Content-Range": f"bytes {sent}-{end}/{size}"}, timeout=300)
                if resp.status_code not in (200, 201, 308):
                    resp.raise_for_status()
                sent += len(chunk)
                progress(sent / size, f"Drive: {sent / 1e6:.0f} / {size / 1e6:.0f} MB")
        file_id = resp.json().get("id", "")
        progress(1.0, "Uploaded to Google Drive")
        return f"gdrive:{file_id}"


PLUGIN = GoogleDriveStorage()
