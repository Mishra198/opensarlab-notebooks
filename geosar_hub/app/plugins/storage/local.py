"""Local disk storage backend (the default; always available)."""

from pathlib import Path

from app.core.config import data_dir
from app.core.registry import PluginInfo


class LocalStorage:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="local",
            name="This computer",
            kind="storage",
            description=f"Files are kept under {data_dir()}.",
        )

    def upload(self, local_path: Path, remote_folder: str, credentials, progress) -> str:
        # Files are downloaded straight into the local store; nothing to do.
        progress(1.0, "Stored locally")
        return str(local_path)


PLUGIN = LocalStorage()
