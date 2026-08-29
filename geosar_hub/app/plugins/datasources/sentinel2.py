"""Sentinel-2 optical data source, via the Copernicus Data Space Ecosystem.

Search uses the public OData catalogue (no login). Download requires a free
CDSE account; an access token is obtained with the password grant against the
CDSE identity server (client_id "cdse-public").
API reference: https://documentation.dataspace.copernicus.eu/APIs/OData.html
"""

from pathlib import Path

import requests

from app.core.registry import CredentialRequirement, PluginInfo

CATALOG_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
DOWNLOAD_URL = "https://download.dataspace.copernicus.eu/odata/v1/Products({pid})/$value"
TOKEN_URL = ("https://identity.dataspace.copernicus.eu/auth/realms/CDSE/"
             "protocol/openid-connect/token")

CDSE_REQ = CredentialRequirement(
    provider="cdse",
    title="Copernicus Data Space (CDSE)",
    signup_url="https://dataspace.copernicus.eu/",
    help_text="Free account. Used to download Sentinel-2 imagery.",
    fields=[
        {"key": "username", "label": "CDSE username (email)", "secret": False},
        {"key": "password", "label": "CDSE password", "secret": True},
    ],
)


def get_cdse_token(username: str, password: str) -> str:
    resp = requests.post(TOKEN_URL, data={
        "grant_type": "password", "client_id": "cdse-public",
        "username": username, "password": password,
    }, timeout=30)
    if resp.status_code != 200:
        raise PermissionError(f"CDSE login failed ({resp.status_code}): {resp.text[:200]}")
    return resp.json()["access_token"]


class Sentinel2Source:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="sentinel2",
            name="Sentinel-2 (optical, 10 m)",
            kind="datasource",
            description="ESA Sentinel-2 L2A/L1C via the Copernicus Data Space "
                        "OData API. The optical counterpart for SAR fusion.",
            credential_requirements=[CDSE_REQ],
        )

    def search(self, wkt: str, start: str, end: str, filters: dict) -> list[dict]:
        product_type = filters.get("product_level", "S2MSI2A")
        max_cloud = float(filters.get("max_cloud_cover", 60))
        parts = [
            "Collection/Name eq 'SENTINEL-2'",
            f"OData.CSC.Intersects(area=geography'SRID=4326;{wkt}')",
            f"ContentDate/Start gt {start}T00:00:00.000Z",
            f"ContentDate/Start lt {end}T23:59:59.999Z",
            ("Attributes/OData.CSC.StringAttribute/any(att:att/Name eq 'productType' "
             f"and att/OData.CSC.StringAttribute/Value eq '{product_type}')"),
            ("Attributes/OData.CSC.DoubleAttribute/any(att:att/Name eq 'cloudCover' "
             f"and att/OData.CSC.DoubleAttribute/Value lt {max_cloud})"),
        ]
        resp = requests.get(CATALOG_URL, params={
            "$filter": " and ".join(parts),
            "$top": int(filters.get("max_results", 50)),
            "$orderby": "ContentDate/Start desc",
        }, timeout=60)
        resp.raise_for_status()
        scenes = []
        for item in resp.json().get("value", []):
            scenes.append({
                "scene_id": item["Id"],
                "scene_name": item["Name"],
                "mission": "sentinel2",
                "product_type": product_type,
                "start_time": item.get("ContentDate", {}).get("Start"),
                "footprint": item.get("GeoFootprint"),
                "size_mb": round(item["ContentLength"] / 1e6, 1) if item.get("ContentLength") else None,
                "extra": {"uuid": item["Id"]},
            })
        return scenes

    def download(self, scene: dict, dest_dir: Path, credentials, progress) -> Path:
        creds = credentials.get("cdse")
        if not creds:
            raise PermissionError(
                "Copernicus Data Space credentials are required to download "
                "Sentinel-2. Add them in Settings.")
        token = get_cdse_token(creds["username"], creds["password"])
        url = DOWNLOAD_URL.format(pid=scene["extra"]["uuid"])
        out = dest_dir / f"{scene['scene_name']}.zip"
        with requests.get(url, headers={"Authorization": f"Bearer {token}"},
                          stream=True, timeout=120, allow_redirects=True) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length", 0)) or None
            done = 0
            with open(out, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    fh.write(chunk)
                    done += len(chunk)
                    if total:
                        progress(done / total, f"{done / 1e6:.0f} / {total / 1e6:.0f} MB")
        progress(1.0, "Download complete")
        return out


PLUGIN = Sentinel2Source()
