# Progress

## Current state (2026-08-29)

Phases 1 and 2 implemented; Phase 3 processor plugin in place (no UI yet).

Works now:
- FastAPI server + plugin registry (auto-discovery, broken-plugin isolation)
- Dashboard: Leaflet map, rectangle/polygon ROI, mission/product/date/cloud
  selectors, search results with footprints, per-download storage choice
  (local / Google Drive / OneDrive / combinations, keep-local toggle)
- Data sources: sentinel1 + nisar (asf_search), sentinel2 (CDSE OData),
  landsat (USGS M2M)
- Credential store: Fernet-encrypted, Settings page generated from plugin
  requirements, secrets never echoed; Google OAuth code flow + OneDrive
  device-code flow wired end to end
- SQLite catalog + background job queue with progress
- Offline pytest suite (24 tests) green; live search tests marked `-m live`

Blocked / untested:
- Live API calls could not be exercised from the dev container (egress proxy
  denies the satellite-data hosts). Run `pytest -m live` locally.
- Downloads, Drive/OneDrive uploads, and HyP3 submission need real accounts.

## Next

1. Phase 3 UI: InSAR pair picker (baseline listing) + HyP3 job tab.
2. Phase 4: co-registered SAR/optical overlay, opacity slider, fused export.
3. Phase 5 analysis plugins per README roadmap.
