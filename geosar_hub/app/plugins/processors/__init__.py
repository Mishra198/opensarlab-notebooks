"""Processor plugin contract.

A processor turns downloaded/searchable scenes into derived products
(interferograms, RTC backscatter, …). Exposes:
    info() -> PluginInfo
    submit(params, credentials) -> dict   (provider-side job reference)
    status(job_ref, credentials) -> dict
    fetch(job_ref, dest_dir, credentials, progress) -> list[Path]
"""
