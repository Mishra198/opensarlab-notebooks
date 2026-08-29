import os
import sys
from pathlib import Path

import pytest

# Make "app" importable when pytest runs from the repo root or geosar_hub/.
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture()
def geosar_home(tmp_path, monkeypatch):
    """Point all persistent state at a throwaway directory."""
    monkeypatch.setenv("GEOSAR_HOME", str(tmp_path / "geosar"))
    return tmp_path / "geosar"


@pytest.fixture()
def client(geosar_home):
    from fastapi.testclient import TestClient
    from app.main import create_app
    return TestClient(create_app())
