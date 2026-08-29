"""Data source plugin contract.

A data source plugin exposes:
    info() -> PluginInfo
    search(wkt, start, end, filters) -> list[dict]   (scene dicts, see below)
    download(scene, dest_dir, credentials, progress) -> Path

Scene dict keys (the frontend renders these):
    scene_id, scene_name, mission, product_type, start_time, footprint
    (GeoJSON geometry), size_mb (float|None), extra (dict of source-specific
    fields needed later for download, e.g. a product UUID or entity id).
"""
