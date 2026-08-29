"""Storage backend plugin contract.

A storage plugin exposes:
    info() -> PluginInfo
    upload(local_path, remote_folder, credentials, progress) -> str (remote ref)

The "local" backend is a no-op marker (files are already on disk); cloud
backends push a copy and the catalog records every location a file lives in.
"""
