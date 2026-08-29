# GeoSAR Hub

A locally hosted, modular web platform for searching, downloading, storing,
processing, and analyzing satellite data over a region of interest you draw
on a map.

**Missions:** Sentinel-1 (SAR), NISAR (SAR, L/S-band), Sentinel-2 (optical),
Landsat 8/9 (optical).

## Quick start

```bash
cd geosar_hub
./install.sh        # one-time: creates .venv and installs dependencies
./run.sh            # starts the server
```

Open **http://127.0.0.1:8000** in your browser.

1. Go to **Settings** — the app lists every account it needs, with sign-up
   links. Fill in the ones you have (all are free):
   - **NASA Earthdata** — downloads Sentinel-1 & NISAR, HyP3 InSAR processing
   - **Copernicus Data Space** — downloads Sentinel-2
   - **USGS EROS (M2M)** — downloads Landsat
   - **Google Drive / OneDrive** — optional cloud storage (Save, then Connect)
2. On the **Dashboard**, draw your region of interest, pick a mission,
   product, and dates, and press **Search**.
3. Tick the scenes you want, choose where to store them (this computer,
   Google Drive, OneDrive — any combination), and press **Download selected**.
4. Watch progress under **Jobs**; everything downloaded is listed under
   **Catalog**.

Credentials are encrypted and stored only on this machine, under `~/GeoSAR`
(change with the `GEOSAR_HOME` environment variable). Data is organized as
`~/GeoSAR/data/<AOI name>/<mission>/`.

## Architecture

Everything is a plugin discovered at startup from `app/plugins/`:

```
app/
  core/        config, plugin registry, encrypted credential store,
               SQLite catalog, background job manager, ROI geometry
  api/         REST endpoints the dashboard calls
  web/         the dashboard (Leaflet map, no build step)
  plugins/
    datasources/  sentinel1, nisar, sentinel2, landsat
    storage/      local, google_drive, onedrive
    processors/   hyp3_insar (InSAR / DInSAR / RTC via ASF HyP3)
    analysis/     Phase-5 modules land here (see roadmap)
```

Deleting a plugin file removes the feature; a plugin that fails to import is
shown as unavailable with its error instead of crashing the server. Each
plugin declares the credentials it needs, and the Settings page is generated
from that — adding a new data source automatically makes the app ask for its
account.

## Roadmap

- [x] **Phase 1** — core server, plugin registry, dashboard with ROI drawing,
      search & download for all four missions, local data store + catalog,
      credential manager
- [x] **Phase 2** — Google Drive & OneDrive storage with per-download choice
      (local / cloud / both)
- [~] **Phase 3** — SAR products via ASF HyP3: InSAR/DInSAR (interferogram,
      coherence, unwrapped phase, displacement), RTC backscatter with
      VV/VH/HH/HV selection *(processor plugin in place; pair-selection UI
      and product rendering next)*
- [ ] **Phase 4** — co-registered optical + SAR display at the same
      resolution with a transparency slider; fused-image export
- [ ] **Phase 5** — analysis plugins: subsidence (MintPy SBAS), ship
      detection (CFAR), bridge/dam change detection (coherence change),
      under-foliage structures (NISAR L-band anomaly), critical-mineral
      indicators (alteration band ratios), ocean chlorophyll (NDCI)

## Tests

```bash
.venv/bin/pytest              # offline suite (no network, no accounts)
.venv/bin/pytest -m live      # hits the real catalogue APIs (search only)
```
