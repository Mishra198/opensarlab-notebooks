"""Landsat 8/9 optical data source, via the USGS M2M (Machine-to-Machine) API.

Requires a free USGS EROS account with M2M access approved
(https://ers.usgs.gov/profile/access) and an application token generated in
the ERS profile. API reference: https://m2m.cr.usgs.gov/api/docs/json/
"""

import time
from pathlib import Path

import requests

from app.core.registry import CredentialRequirement, PluginInfo

M2M_URL = "https://m2m.cr.usgs.gov/api/api/json/stable/"
DEFAULT_DATASET = "landsat_ot_c2_l2"  # Landsat 8/9 Collection 2 Level-2

USGS_REQ = CredentialRequirement(
    provider="usgs_m2m",
    title="USGS EROS (M2M)",
    signup_url="https://ers.usgs.gov/register",
    help_text=("Free account. Used to download Landsat. After registering, request "
               "M2M access at ers.usgs.gov/profile/access and create an "
               "application token in your ERS profile."),
    fields=[
        {"key": "username", "label": "USGS username", "secret": False},
        {"key": "app_token", "label": "M2M application token", "secret": True},
    ],
)


def _m2m_post(endpoint: str, payload: dict, api_key: str | None = None) -> dict:
    headers = {"X-Auth-Token": api_key} if api_key else {}
    resp = requests.post(M2M_URL + endpoint, json=payload, headers=headers, timeout=60)
    resp.raise_for_status()
    body = resp.json()
    if body.get("errorCode"):
        raise RuntimeError(f"M2M {endpoint} error {body['errorCode']}: {body.get('errorMessage')}")
    return body["data"]


def _login(credentials) -> str:
    creds = credentials.get("usgs_m2m")
    if not creds:
        raise PermissionError(
            "USGS M2M credentials are required for Landsat. Add them in Settings.")
    return _m2m_post("login-token", {
        "username": creds["username"], "token": creds["app_token"]})


class LandsatSource:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="landsat",
            name="Landsat 8/9 (optical, 30 m)",
            kind="datasource",
            description="USGS Landsat Collection 2 via the M2M API. Long optical "
                        "archive for change detection and mineral indices.",
            credential_requirements=[USGS_REQ],
        )

    def search(self, wkt: str, start: str, end: str, filters: dict) -> list[dict]:
        # M2M spatial filter is a bounding box; derive it from the ROI WKT.
        from shapely import wkt as shapely_wkt
        min_lon, min_lat, max_lon, max_lat = shapely_wkt.loads(wkt).bounds
        api_key = _login(filters["_credentials"])
        try:
            data = _m2m_post("scene-search", {
                "datasetName": filters.get("dataset", DEFAULT_DATASET),
                "maxResults": int(filters.get("max_results", 50)),
                "sceneFilter": {
                    "spatialFilter": {
                        "filterType": "mbr",
                        "lowerLeft": {"latitude": min_lat, "longitude": min_lon},
                        "upperRight": {"latitude": max_lat, "longitude": max_lon},
                    },
                    "acquisitionFilter": {"start": start, "end": end},
                    "cloudCoverFilter": {
                        "max": int(filters.get("max_cloud_cover", 60)),
                        "includeUnknown": False,
                    },
                },
            }, api_key)
        finally:
            try:
                _m2m_post("logout", {}, api_key)
            except Exception:
                pass
        scenes = []
        for item in data.get("results", []):
            scenes.append({
                "scene_id": item["entityId"],
                "scene_name": item.get("displayId", item["entityId"]),
                "mission": "landsat",
                "product_type": filters.get("dataset", DEFAULT_DATASET),
                "start_time": (item.get("temporalCoverage") or {}).get("startDate"),
                "footprint": item.get("spatialCoverage"),
                "size_mb": None,
                "extra": {"entity_id": item["entityId"],
                          "dataset": filters.get("dataset", DEFAULT_DATASET),
                          "cloud_cover": item.get("cloudCover")},
            })
        return scenes

    def download(self, scene: dict, dest_dir: Path, credentials, progress) -> Path:
        api_key = _login(credentials)
        entity_id = scene["extra"]["entity_id"]
        dataset = scene["extra"]["dataset"]
        try:
            progress(0.05, "Requesting download from USGS")
            options = _m2m_post("download-options", {
                "datasetName": dataset, "entityIds": [entity_id]}, api_key)
            bundle = next((o for o in options if o.get("available") and
                           "bundle" in (o.get("productName") or "").lower()), None) \
                or next((o for o in options if o.get("available")), None)
            if not bundle:
                raise RuntimeError("USGS reports no downloadable product for this scene.")
            req = _m2m_post("download-request", {
                "downloads": [{"entityId": entity_id, "productId": bundle["id"],
                               "label": "geosar"}]}, api_key)
            url = None
            if req.get("availableDownloads"):
                url = req["availableDownloads"][0]["url"]
            else:
                # USGS stages some downloads; poll until the URL is ready.
                for _ in range(30):
                    time.sleep(10)
                    ready = _m2m_post("download-retrieve", {"label": "geosar"}, api_key)
                    avail = ready.get("available") or []
                    if avail:
                        url = avail[0]["url"]
                        break
                    progress(0.1, "Waiting for USGS to stage the file…")
            if not url:
                raise TimeoutError("USGS did not stage the download within 5 minutes; retry later.")
        finally:
            try:
                _m2m_post("logout", {}, api_key)
            except Exception:
                pass

        out = dest_dir / f"{scene['scene_name']}.tar"
        with requests.get(url, stream=True, timeout=120, allow_redirects=True) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length", 0)) or None
            done = 0
            with open(out, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    fh.write(chunk)
                    done += len(chunk)
                    if total:
                        progress(0.1 + 0.9 * done / total,
                                 f"{done / 1e6:.0f} / {total / 1e6:.0f} MB")
        progress(1.0, "Download complete")
        return out


PLUGIN = LandsatSource()
