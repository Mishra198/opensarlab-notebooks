SQUARE = {"type": "Polygon", "coordinates": [[
    [-122.6, 37.6], [-122.2, 37.6], [-122.2, 37.9], [-122.6, 37.9], [-122.6, 37.6]]]}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_index_serves_dashboard(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "GeoSAR Hub" in r.text


def test_plugins_listed(client):
    plugins = client.get("/api/plugins").json()
    kinds = {p["kind"] for p in plugins}
    assert "datasource" in kinds and "storage" in kinds
    assert any(p["id"] == "sentinel1" for p in plugins)


def test_credential_requirements_and_save(client):
    reqs = client.get("/api/credentials/requirements").json()
    providers = {r["provider"] for r in reqs}
    assert "earthdata" in providers
    assert all(r["configured"] is False for r in reqs)

    r = client.post("/api/credentials/earthdata",
                    json={"fields": {"username": "user-xyz", "password": "pw-secret-456"}})
    assert r.status_code == 200

    resp = client.get("/api/credentials/requirements")
    ed = next(r for r in resp.json() if r["provider"] == "earthdata")
    assert ed["configured"] is True
    # Saved secrets are never echoed back to the browser.
    assert "pw-secret-456" not in resp.text


def test_save_unknown_provider_404(client):
    r = client.post("/api/credentials/nope", json={"fields": {"a": "b"}})
    assert r.status_code == 404


def test_search_rejects_bad_roi(client):
    r = client.post("/api/search", json={
        "mission": "sentinel1", "roi": {"type": "Point", "coordinates": [0, 0]},
        "start": "2024-01-01", "end": "2024-01-31"})
    assert r.status_code == 400


def test_search_unknown_mission_404(client):
    r = client.post("/api/search", json={
        "mission": "spy-sat", "roi": SQUARE,
        "start": "2024-01-01", "end": "2024-01-31"})
    assert r.status_code == 404


def test_download_requires_scenes(client):
    r = client.post("/api/download", json={
        "mission": "sentinel1", "aoi_name": "X", "scenes": []})
    assert r.status_code == 400


def test_storage_status(client):
    status = client.get("/api/storage/status").json()
    assert status["local"]["connected"] is True
    assert status["google_drive"]["connected"] is False
