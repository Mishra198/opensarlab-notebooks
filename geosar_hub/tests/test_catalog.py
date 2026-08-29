from app.core.catalog import Catalog


def test_record_and_list(tmp_path):
    cat = Catalog(tmp_path / "cat.db")
    cat.record("S1A_SCENE", "sentinel1", "SLC", "Delhi", "/data/x.zip", 1000, ["local"])
    rows = cat.list()
    assert len(rows) == 1
    assert rows[0]["scene_name"] == "S1A_SCENE"
    assert rows[0]["storage_locations"] == ["local"]


def test_upsert_same_scene(tmp_path):
    cat = Catalog(tmp_path / "cat.db")
    cat.record("S1A_SCENE", "sentinel1", "SLC", "Delhi", "/a", 1, ["local"])
    cat.record("S1A_SCENE", "sentinel1", "SLC", "Delhi", "/b", 2, ["local", "google_drive"])
    rows = cat.list()
    assert len(rows) == 1
    assert rows[0]["path"] == "/b"
    assert rows[0]["storage_locations"] == ["local", "google_drive"]


def test_add_storage_location(tmp_path):
    cat = Catalog(tmp_path / "cat.db")
    cat.record("SC", "landsat", "l2", "AOI", "/c", 5, ["local"])
    cat.add_storage_location("SC", "AOI", "onedrive")
    cat.add_storage_location("SC", "AOI", "onedrive")  # idempotent
    assert cat.list()[0]["storage_locations"] == ["local", "onedrive"]


def test_filter_by_aoi(tmp_path):
    cat = Catalog(tmp_path / "cat.db")
    cat.record("A", "sentinel2", "L2A", "AOI-1", None, None, [])
    cat.record("B", "sentinel2", "L2A", "AOI-2", None, None, [])
    assert [r["scene_name"] for r in cat.list("AOI-1")] == ["A"]
