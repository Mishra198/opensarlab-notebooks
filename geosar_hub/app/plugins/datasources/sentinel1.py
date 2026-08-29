"""Sentinel-1 SAR data source, via the ASF Search API (asf_search).

Searching is anonymous; downloading requires a NASA Earthdata Login.
API reference: https://docs.asf.alaska.edu/asf_search/basics/
"""

from pathlib import Path

import asf_search as asf

from app.core.registry import CredentialRequirement, PluginInfo

EARTHDATA_REQ = CredentialRequirement(
    provider="earthdata",
    title="NASA Earthdata Login",
    signup_url="https://urs.earthdata.nasa.gov/users/new",
    help_text=("Free account. Used to download Sentinel-1 and NISAR data from the "
               "Alaska Satellite Facility, and for HyP3 InSAR processing."),
    fields=[
        {"key": "username", "label": "Earthdata username", "secret": False},
        {"key": "password", "label": "Earthdata password", "secret": True},
    ],
)

PRODUCT_LEVELS = {
    "SLC": "SLC",          # for interferometry
    "GRD": "GRD_HD",       # for backscatter / ship detection
}


def _scene_from_product(p, mission: str) -> dict:
    props = p.properties
    return {
        "scene_id": props.get("fileID") or props.get("sceneName"),
        "scene_name": props.get("sceneName"),
        "mission": mission,
        "product_type": props.get("processingLevel"),
        "start_time": props.get("startTime"),
        "footprint": p.geometry,
        "size_mb": round(props["bytes"] / 1e6, 1) if props.get("bytes") else None,
        "extra": {
            "polarization": props.get("polarization"),
            "flight_direction": props.get("flightDirection"),
            "path_number": props.get("pathNumber"),
            "frame_number": props.get("frameNumber"),
            "url": props.get("url"),
        },
    }


def _download_asf(scene: dict, dest_dir: Path, credentials, progress) -> Path:
    creds = credentials.get("earthdata")
    if not creds:
        raise PermissionError(
            "NASA Earthdata credentials are required to download. "
            "Add them in Settings.")
    session = asf.ASFSession()
    session.auth_with_creds(creds["username"], creds["password"])
    url = scene["extra"]["url"]
    filename = url.rsplit("/", 1)[-1]
    progress(0.05, f"Downloading {filename}")
    asf.download_url(url=url, path=str(dest_dir), filename=filename, session=session)
    progress(1.0, "Download complete")
    return dest_dir / filename


class Sentinel1Source:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="sentinel1",
            name="Sentinel-1 (SAR, C-band)",
            kind="datasource",
            description="ESA Sentinel-1 SLC/GRD via ASF. SLC feeds InSAR/DInSAR; "
                        "GRD feeds backscatter products (VV/VH/HH/HV).",
            credential_requirements=[EARTHDATA_REQ],
        )

    def search(self, wkt: str, start: str, end: str, filters: dict) -> list[dict]:
        level = PRODUCT_LEVELS.get(filters.get("product_level", "SLC"), "SLC")
        kwargs = dict(
            platform=[asf.PLATFORM.SENTINEL1],
            processingLevel=level,
            intersectsWith=wkt,
            start=start,
            end=end,
            maxResults=int(filters.get("max_results", 50)),
        )
        if filters.get("beam_mode"):
            kwargs["beamMode"] = filters["beam_mode"]
        if filters.get("polarization"):
            kwargs["polarization"] = filters["polarization"]
        results = asf.geo_search(**kwargs)
        return [_scene_from_product(p, "sentinel1") for p in results]

    def download(self, scene: dict, dest_dir: Path, credentials, progress) -> Path:
        return _download_asf(scene, dest_dir, credentials, progress)


PLUGIN = Sentinel1Source()
