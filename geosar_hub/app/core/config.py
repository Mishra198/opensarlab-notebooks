"""Application configuration and filesystem layout.

All persistent state lives under GEOSAR_HOME (default: ~/GeoSAR):
    credentials.enc / credentials.key   encrypted credential store
    catalog.db                          SQLite catalog of holdings
    data/<AOI name>/<mission>/          downloaded scenes
    tokens/                             cached OAuth tokens (Drive/OneDrive)
"""

import os
from pathlib import Path


def geosar_home() -> Path:
    home = Path(os.environ.get("GEOSAR_HOME", Path.home() / "GeoSAR"))
    home.mkdir(parents=True, exist_ok=True)
    return home


def data_dir() -> Path:
    d = geosar_home() / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def tokens_dir() -> Path:
    d = geosar_home() / "tokens"
    d.mkdir(parents=True, exist_ok=True)
    return d


def catalog_path() -> Path:
    return geosar_home() / "catalog.db"


def scene_dir(aoi_name: str, mission: str) -> Path:
    safe_aoi = "".join(c if c.isalnum() or c in "-_ " else "_" for c in aoi_name).strip() or "unnamed_aoi"
    d = data_dir() / safe_aoi / mission
    d.mkdir(parents=True, exist_ok=True)
    return d
