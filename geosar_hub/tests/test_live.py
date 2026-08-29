"""Live API tests — hit the real satellite catalogues (no credentials needed
for searching; downloads are not exercised).

Run on a machine with open internet:
    pytest -m live geosar_hub/tests/test_live.py
"""

import pytest

pytestmark = pytest.mark.live

WKT = "POLYGON((-122.6 37.6,-122.2 37.6,-122.2 37.9,-122.6 37.9,-122.6 37.6))"


def test_sentinel1_search_returns_scenes():
    from app.plugins.datasources.sentinel1 import PLUGIN
    scenes = PLUGIN.search(WKT, "2024-06-01", "2024-06-30",
                           {"product_level": "SLC", "max_results": 5})
    assert scenes, "expected at least one Sentinel-1 SLC over SF Bay in June 2024"
    s = scenes[0]
    assert s["mission"] == "sentinel1" and s["footprint"] and s["extra"]["url"]


def test_nisar_search_executes():
    from app.plugins.datasources.nisar import PLUGIN
    # NISAR coverage is still growing; assert the query executes, not counts.
    scenes = PLUGIN.search(WKT, "2025-01-01", "2026-08-01", {"max_results": 5})
    assert isinstance(scenes, list)


def test_sentinel2_search_returns_scenes():
    from app.plugins.datasources.sentinel2 import PLUGIN
    scenes = PLUGIN.search(WKT, "2024-06-01", "2024-06-30",
                           {"product_level": "S2MSI2A", "max_cloud_cover": 80,
                            "max_results": 5})
    assert scenes, "expected at least one Sentinel-2 L2A over SF Bay in June 2024"
    assert scenes[0]["extra"]["uuid"]
