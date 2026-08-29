"""REST API for the dashboard.

Everything the frontend does goes through these endpoints. The server binds
to 127.0.0.1 by default: this is a single-user local application and the API
performs no authentication of its own.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.core import state
from app.core.config import geosar_home, scene_dir
from app.core.geometry import geojson_to_wkt
from app.core.jobs import jobs
from app.core.registry import registry

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------- core

@router.get("/health")
def health():
    return {"status": "ok", "home": str(geosar_home())}


@router.get("/plugins")
def list_plugins():
    return [{
        "id": p.id, "name": p.name, "kind": p.kind, "phase": p.phase,
        "description": p.description, "available": p.available, "error": p.error,
    } for p in registry.all()]


# ---------------------------------------------------------------- credentials

@router.get("/credentials/requirements")
def credential_requirements():
    """Everything the installed plugins need, plus whether each is already set.

    This is how the software 'asks for all the credentials it needs': the
    Settings page renders one form per entry. Secret values are never echoed.
    """
    configured = set(state.credentials.configured_providers())
    return [{
        "provider": r.provider, "title": r.title, "signup_url": r.signup_url,
        "help_text": r.help_text, "fields": r.fields,
        "configured": r.provider in configured,
    } for r in registry.credential_requirements()]


class CredentialPayload(BaseModel):
    fields: dict[str, str]


@router.post("/credentials/{provider}")
def save_credentials(provider: str, payload: CredentialPayload):
    known = {r.provider for r in registry.credential_requirements()}
    if provider not in known:
        raise HTTPException(404, f"Unknown credential provider '{provider}'")
    state.credentials.set(provider, payload.fields)
    return {"saved": True, "provider": provider}


@router.delete("/credentials/{provider}")
def delete_credentials(provider: str):
    state.credentials.delete(provider)
    return {"deleted": True, "provider": provider}


# ---------------------------------------------------------------- search

class SearchRequest(BaseModel):
    mission: str                      # datasource plugin id
    roi: dict                         # GeoJSON geometry drawn on the map
    start: str                        # YYYY-MM-DD
    end: str
    filters: dict = Field(default_factory=dict)


@router.post("/search")
def search(req: SearchRequest):
    plugin = registry.get(req.mission)
    if not plugin or plugin.kind != "datasource" or not plugin.available:
        raise HTTPException(404, f"No data source plugin '{req.mission}'")
    try:
        wkt = geojson_to_wkt(req.roi)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    filters = dict(req.filters)
    filters["_credentials"] = state.credentials  # Landsat needs auth to search
    try:
        scenes = plugin.instance.search(wkt, req.start, req.end, filters)
    except PermissionError as exc:
        raise HTTPException(401, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Search against {plugin.name} failed: {exc}")
    return {"mission": req.mission, "count": len(scenes), "scenes": scenes}


# ---------------------------------------------------------------- download

class DownloadRequest(BaseModel):
    mission: str
    aoi_name: str = "My AOI"
    scenes: list[dict]                # scene dicts as returned by /search
    storage: list[str] = Field(default_factory=lambda: ["local"])
    keep_local: bool = True           # False + cloud storage = push then delete


def _download_job(job, plugin, scenes, aoi_name, storage_ids, keep_local):
    dest = scene_dir(aoi_name, plugin.id)
    n = len(scenes)
    for i, scene in enumerate(scenes):
        base = i / n

        def progress(frac, msg, base=base):
            job.progress = base + frac / n
            job.message = f"[{i + 1}/{n}] {scene['scene_name']}: {msg}"

        path = plugin.instance.download(scene, dest, state.credentials, progress)
        locations = ["local"] if keep_local else []
        for sid in storage_ids:
            if sid == "local":
                continue
            backend = registry.get(sid)
            if not backend or backend.kind != "storage" or not backend.available:
                raise RuntimeError(f"Storage backend '{sid}' is not available")
            backend.instance.upload(path, f"{aoi_name}/{plugin.id}",
                                    state.credentials, progress)
            locations.append(sid)
        if not keep_local and len(storage_ids) > 0 and storage_ids != ["local"]:
            Path(path).unlink(missing_ok=True)
            path = None
        state.catalog.record(
            scene_name=scene["scene_name"], mission=plugin.id,
            product_type=scene.get("product_type"), aoi_name=aoi_name,
            path=str(path) if path else None,
            size_bytes=Path(path).stat().st_size if path else None,
            storage_locations=locations)
    job.result = {"downloaded": n, "dest": str(dest)}


@router.post("/download")
def download(req: DownloadRequest):
    plugin = registry.get(req.mission)
    if not plugin or plugin.kind != "datasource" or not plugin.available:
        raise HTTPException(404, f"No data source plugin '{req.mission}'")
    if not req.scenes:
        raise HTTPException(400, "No scenes selected")
    job = jobs.submit(
        "download", f"{len(req.scenes)} × {plugin.name} → {req.aoi_name}",
        _download_job, plugin, req.scenes, req.aoi_name, req.storage, req.keep_local)
    return {"job_id": job.id}


# ---------------------------------------------------------------- jobs & catalog

@router.get("/jobs")
def list_jobs():
    return jobs.list()


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "No such job")
    return job.to_dict()


@router.get("/catalog")
def catalog(aoi_name: str | None = None):
    return state.catalog.list(aoi_name)


# ---------------------------------------------------------------- cloud connect

@router.get("/storage/status")
def storage_status():
    out = {}
    for p in registry.by_kind("storage"):
        if p.id == "local":
            out[p.id] = {"connected": True}
        else:
            try:
                mod = __import__(f"app.plugins.storage.{p.id}", fromlist=["is_connected"])
                out[p.id] = {"connected": mod.is_connected()}
            except Exception:
                out[p.id] = {"connected": False}
    return out


def _gdrive_redirect_uri(request: Request) -> str:
    # Google requires the exact redirect URI used in the auth request.
    return str(request.base_url).rstrip("/") + "/api/storage/google_drive/callback"


@router.post("/storage/google_drive/connect")
def gdrive_connect(request: Request):
    from app.plugins.storage import google_drive as gd
    creds = state.credentials.get("google_drive")
    if not creds or "client_id" not in creds:
        raise HTTPException(400, "Save your Google OAuth client ID and secret first.")
    redirect = _gdrive_redirect_uri(request)
    return {"auth_url": gd.build_auth_url(creds["client_id"], redirect, state="geosar")}


@router.get("/storage/google_drive/callback")
def gdrive_callback(code: str, request: Request):
    from app.plugins.storage import google_drive as gd
    creds = state.credentials.get("google_drive")
    if not creds:
        raise HTTPException(400, "Google Drive client credentials are missing.")
    gd.exchange_code(code, creds["client_id"], creds.get("client_secret", ""),
                     _gdrive_redirect_uri(request))
    return HTMLResponse("<h3>Google Drive connected.</h3>You can close this tab "
                        "and return to GeoSAR Hub.")


@router.post("/storage/onedrive/connect")
def onedrive_connect():
    from app.plugins.storage import onedrive as od
    creds = state.credentials.get("onedrive")
    if not creds or "client_id" not in creds:
        raise HTTPException(400, "Save your OneDrive application (client) ID first.")
    flow = od.start_device_flow(creds["client_id"])
    return {"user_code": flow["user_code"], "verification_uri": flow["verification_uri"],
            "device_code": flow["device_code"], "interval": flow.get("interval", 5)}


class OneDrivePoll(BaseModel):
    device_code: str


@router.post("/storage/onedrive/poll")
def onedrive_poll(payload: OneDrivePoll):
    from app.plugins.storage import onedrive as od
    creds = state.credentials.get("onedrive")
    try:
        result = od.poll_device_flow(creds["client_id"], payload.device_code)
    except PermissionError as exc:
        raise HTTPException(401, str(exc))
    return {"status": result}
