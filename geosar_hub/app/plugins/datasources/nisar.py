"""NISAR (NASA-ISRO SAR, L+S band) data source, via the ASF Search API.

NISAR products are distributed by the ASF DAAC and searchable through the
same CMR-backed API as Sentinel-1 (asf_search's NISAR dataset). L-band is the
band of interest for under-foliage structure mapping (Phase 5).
"""

from pathlib import Path

import asf_search as asf

from app.core.registry import PluginInfo
from .sentinel1 import EARTHDATA_REQ, _download_asf, _scene_from_product


class NisarSource:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="nisar",
            name="NISAR (SAR, L/S-band)",
            kind="datasource",
            description="NASA-ISRO SAR mission via ASF DAAC. L-band SAR for "
                        "InSAR, biomass, and under-canopy applications.",
            credential_requirements=[EARTHDATA_REQ],
        )

    def search(self, wkt: str, start: str, end: str, filters: dict) -> list[dict]:
        kwargs = dict(
            dataset=asf.DATASET.NISAR,
            intersectsWith=wkt,
            start=start,
            end=end,
            maxResults=int(filters.get("max_results", 50)),
        )
        if filters.get("product_level"):
            kwargs["processingLevel"] = filters["product_level"]
        results = asf.search(**kwargs)
        return [_scene_from_product(p, "nisar") for p in results]

    def download(self, scene: dict, dest_dir: Path, credentials, progress) -> Path:
        return _download_asf(scene, dest_dir, credentials, progress)


PLUGIN = NisarSource()
