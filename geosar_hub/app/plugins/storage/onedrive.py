"""OneDrive storage backend via the Microsoft Graph API (plain REST).

The user registers a free app in Microsoft Entra (portal.azure.com →
App registrations, "Personal Microsoft accounts" audience, public client)
and pastes its Application (client) ID into Settings. The Connect button
runs the OAuth device-code flow: Settings shows a code, the user enters it
at microsoft.com/devicelogin. Tokens are cached locally and refreshed.

API references:
  https://learn.microsoft.com/entra/identity-platform/v2-oauth2-device-code
  https://learn.microsoft.com/onedrive/developer/rest-api/api/driveitem_createuploadsession
"""

import json
import time
from pathlib import Path

import requests

from app.core.config import tokens_dir
from app.core.registry import CredentialRequirement, PluginInfo

DEVICECODE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
GRAPH = "https://graph.microsoft.com/v1.0"
SCOPE = "Files.ReadWrite offline_access"

ONEDRIVE_REQ = CredentialRequirement(
    provider="onedrive",
    title="Microsoft OneDrive",
    signup_url="https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps/ApplicationsListBlade",
    help_text=("Register a free app in Microsoft Entra (supported accounts: personal "
               "Microsoft accounts; enable 'Allow public client flows'), paste its "
               "Application (client) ID here, then press Connect."),
    fields=[
        {"key": "client_id", "label": "Application (client) ID", "secret": False},
    ],
)

_token_path = lambda: tokens_dir() / "onedrive.json"


def start_device_flow(client_id: str) -> dict:
    resp = requests.post(DEVICECODE_URL, data={"client_id": client_id, "scope": SCOPE},
                         timeout=30)
    resp.raise_for_status()
    return resp.json()  # device_code, user_code, verification_uri, interval, expires_in


def poll_device_flow(client_id: str, device_code: str) -> str:
    """One poll. Returns 'pending', 'ok', or raises on a hard failure."""
    resp = requests.post(TOKEN_URL, data={
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        "client_id": client_id, "device_code": device_code}, timeout=30)
    body = resp.json()
    if resp.status_code == 200:
        body["obtained_at"] = time.time()
        _token_path().write_text(json.dumps(body))
        return "ok"
    if body.get("error") in ("authorization_pending", "slow_down"):
        return "pending"
    raise PermissionError(f"OneDrive sign-in failed: {body.get('error_description', body)}")


def _access_token(credentials) -> str:
    path = _token_path()
    if not path.exists():
        raise PermissionError("OneDrive is not connected yet. Use Settings → Connect.")
    tok = json.loads(path.read_text())
    if time.time() - tok.get("obtained_at", 0) > tok.get("expires_in", 3600) - 120:
        creds = credentials.get("onedrive") or {}
        resp = requests.post(TOKEN_URL, data={
            "grant_type": "refresh_token", "client_id": creds.get("client_id"),
            "refresh_token": tok["refresh_token"], "scope": SCOPE}, timeout=30)
        resp.raise_for_status()
        fresh = resp.json()
        tok.update(fresh)
        tok["obtained_at"] = time.time()
        path.write_text(json.dumps(tok))
    return tok["access_token"]


def is_connected() -> bool:
    return _token_path().exists()


class OneDriveStorage:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="onedrive",
            name="Microsoft OneDrive",
            kind="storage",
            phase=2,
            description="Push downloaded data to Apps/GeoSAR in OneDrive.",
            credential_requirements=[ONEDRIVE_REQ],
        )

    def upload(self, local_path: Path, remote_folder: str, credentials, progress) -> str:
        token = _access_token(credentials)
        headers = {"Authorization": f"Bearer {token}"}
        remote = f"GeoSAR/{remote_folder}/{local_path.name}" if remote_folder \
            else f"GeoSAR/{local_path.name}"

        size = local_path.stat().st_size
        sess = requests.post(
            f"{GRAPH}/me/drive/root:/{remote}:/createUploadSession",
            headers=headers,
            json={"item": {"@microsoft.graph.conflictBehavior": "replace"}}, timeout=30)
        sess.raise_for_status()
        upload_url = sess.json()["uploadUrl"]

        chunk_size = 10 * 320 * 1024  # multiple of 320 KiB, per Graph docs
        sent = 0
        resp = None
        with open(local_path, "rb") as fh:
            while sent < size:
                chunk = fh.read(chunk_size)
                end = sent + len(chunk) - 1
                resp = requests.put(upload_url, data=chunk, headers={
                    "Content-Range": f"bytes {sent}-{end}/{size}"}, timeout=300)
                if resp.status_code not in (200, 201, 202):
                    resp.raise_for_status()
                sent += len(chunk)
                progress(sent / size, f"OneDrive: {sent / 1e6:.0f} / {size / 1e6:.0f} MB")
        item_id = (resp.json() or {}).get("id", "") if resp is not None else ""
        progress(1.0, "Uploaded to OneDrive")
        return f"onedrive:{item_id}"


PLUGIN = OneDriveStorage()
