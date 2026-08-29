from app.core.credentials import CredentialStore


def test_set_get_roundtrip(geosar_home):
    geosar_home.mkdir(parents=True, exist_ok=True)
    store = CredentialStore(geosar_home)
    store.set("earthdata", {"username": "alice", "password": "s3cret"})
    assert store.get("earthdata") == {"username": "alice", "password": "s3cret"}
    assert store.configured_providers() == ["earthdata"]


def test_secrets_encrypted_at_rest(geosar_home):
    geosar_home.mkdir(parents=True, exist_ok=True)
    store = CredentialStore(geosar_home)
    store.set("cdse", {"username": "bob@example.com", "password": "hunter2"})
    raw = (geosar_home / "credentials.enc").read_bytes()
    assert b"hunter2" not in raw
    assert b"bob@example.com" not in raw


def test_update_merges_and_delete(geosar_home):
    geosar_home.mkdir(parents=True, exist_ok=True)
    store = CredentialStore(geosar_home)
    store.set("usgs_m2m", {"username": "carol"})
    store.set("usgs_m2m", {"app_token": "tok123"})
    assert store.get("usgs_m2m") == {"username": "carol", "app_token": "tok123"}
    store.delete("usgs_m2m")
    assert store.get("usgs_m2m") is None


def test_blank_values_ignored(geosar_home):
    geosar_home.mkdir(parents=True, exist_ok=True)
    store = CredentialStore(geosar_home)
    store.set("earthdata", {"username": "dave", "password": ""})
    assert store.get("earthdata") == {"username": "dave"}
