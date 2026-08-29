"""SQLite catalog of downloaded holdings.

One row per downloaded scene file. storage_locations is a JSON list such as
["local", "google_drive"] recording every place the file was pushed.
"""

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from .config import catalog_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_name TEXT NOT NULL,
    mission TEXT NOT NULL,
    product_type TEXT,
    aoi_name TEXT NOT NULL,
    path TEXT,
    size_bytes INTEGER,
    downloaded_at TEXT,
    storage_locations TEXT NOT NULL DEFAULT '[]',
    UNIQUE(scene_name, aoi_name)
);
"""


class Catalog:
    def __init__(self, db_path: Path | None = None):
        self._path = db_path or catalog_path()
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self):
        return sqlite3.connect(self._path)

    def record(self, scene_name: str, mission: str, product_type: str,
               aoi_name: str, path: str | None, size_bytes: int | None,
               storage_locations: list[str]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """INSERT INTO scenes
                   (scene_name, mission, product_type, aoi_name, path,
                    size_bytes, downloaded_at, storage_locations)
                   VALUES (?,?,?,?,?,?,?,?)
                   ON CONFLICT(scene_name, aoi_name) DO UPDATE SET
                     path=excluded.path, size_bytes=excluded.size_bytes,
                     downloaded_at=excluded.downloaded_at,
                     storage_locations=excluded.storage_locations""",
                (scene_name, mission, product_type, aoi_name, path, size_bytes,
                 datetime.now(timezone.utc).isoformat(), json.dumps(storage_locations)),
            )

    def add_storage_location(self, scene_name: str, aoi_name: str, location: str) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT storage_locations FROM scenes WHERE scene_name=? AND aoi_name=?",
                (scene_name, aoi_name)).fetchone()
            if not row:
                return
            locs = json.loads(row[0])
            if location not in locs:
                locs.append(location)
            conn.execute(
                "UPDATE scenes SET storage_locations=? WHERE scene_name=? AND aoi_name=?",
                (json.dumps(locs), scene_name, aoi_name))

    def list(self, aoi_name: str | None = None) -> list[dict]:
        q = ("SELECT scene_name, mission, product_type, aoi_name, path, "
             "size_bytes, downloaded_at, storage_locations FROM scenes")
        args: tuple = ()
        if aoi_name:
            q += " WHERE aoi_name=?"
            args = (aoi_name,)
        q += " ORDER BY downloaded_at DESC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(q, args).fetchall()
        keys = ["scene_name", "mission", "product_type", "aoi_name", "path",
                "size_bytes", "downloaded_at", "storage_locations"]
        out = []
        for r in rows:
            d = dict(zip(keys, r))
            d["storage_locations"] = json.loads(d["storage_locations"])
            out.append(d)
        return out
