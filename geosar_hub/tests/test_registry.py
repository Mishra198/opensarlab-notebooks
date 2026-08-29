from app.core.registry import PluginRegistry


def make_registry():
    reg = PluginRegistry()
    reg.discover()
    return reg


def test_discovers_all_datasources():
    reg = make_registry()
    ids = {p.id for p in reg.by_kind("datasource")}
    assert {"sentinel1", "nisar", "sentinel2", "landsat"} <= ids


def test_discovers_storage_backends():
    reg = make_registry()
    ids = {p.id for p in reg.all() if p.kind == "storage"}
    assert {"local", "google_drive", "onedrive"} <= ids


def test_credential_requirements_deduplicated():
    # sentinel1, nisar, and hyp3 all need Earthdata; Settings must ask once.
    reg = make_registry()
    providers = [r.provider for r in reg.credential_requirements()]
    assert providers.count("earthdata") == 1
    assert {"earthdata", "cdse", "usgs_m2m", "google_drive", "onedrive"} <= set(providers)


def test_broken_plugin_does_not_crash_discovery(tmp_path):
    # A plugin that raises on import is registered as unavailable.
    import app.plugins.datasources as ds_pkg
    bad = tmp_path / "broken.py"
    bad.write_text("raise RuntimeError('boom')\nPLUGIN = None\n")
    ds_pkg.__path__.append(str(tmp_path))
    try:
        reg = make_registry()
        broken = reg.get("broken")
        assert broken is not None
        assert broken.available is False
        assert "boom" in broken.error
        # And the healthy plugins are still there.
        assert reg.get("sentinel1").available
    finally:
        ds_pkg.__path__.remove(str(tmp_path))
