"""Analysis plugin contract (Phase 5).

Planned modules, each an independent file here:
    subsidence.py       MintPy SBAS time series -> velocity map (mm/yr)
    ships.py            CFAR ship detection on Sentinel-1 GRD
    change_detection.py coherence/amplitude change over structure footprints
    foliage.py          L-band (NISAR) under-canopy anomaly indicator
    minerals.py         alteration band-ratio prospect indicators
    chlorophyll.py      NDCI-style ocean chlorophyll estimate

An analysis plugin exposes:
    info() -> PluginInfo
    run(params, credentials, progress) -> dict (output layers + report path)
"""
