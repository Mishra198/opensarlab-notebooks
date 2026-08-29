# External APIs used by GeoSAR Hub

Endpoints and auth flows each plugin codes against, with the documentation
they were taken from. Search endpoints are public; downloads need accounts.

| Provider | Used for | Endpoint / library | Auth | Docs |
|---|---|---|---|---|
| ASF Search (NASA CMR) | Sentinel-1 & NISAR search + download | `asf_search` Python package (v13 verified: `DATASET.NISAR`, `geo_search`, `ASFSession.auth_with_creds`, `download_url`) | Earthdata username/password | https://docs.asf.alaska.edu/asf_search/basics/ |
| ASF HyP3 | On-demand InSAR/DInSAR/RTC processing | `hyp3_sdk` (`submit_insar_job`, `submit_rtc_job`, `download_files`) | Earthdata username/password | https://hyp3-docs.asf.alaska.edu/using/sdk/ |
| Copernicus Data Space | Sentinel-2 search | `GET https://catalogue.dataspace.copernicus.eu/odata/v1/Products` with `OData.CSC.Intersects`, `productType`, `cloudCover` filters | none | https://documentation.dataspace.copernicus.eu/APIs/OData.html |
| Copernicus Data Space | Sentinel-2 download | `GET https://download.dataspace.copernicus.eu/odata/v1/Products(id)/$value` | Bearer token from `POST …/realms/CDSE/protocol/openid-connect/token` (password grant, client `cdse-public`) | same |
| USGS M2M | Landsat search + download | `POST https://m2m.cr.usgs.gov/api/api/json/stable/{login-token, scene-search, download-options, download-request, download-retrieve, logout}` | username + application token (M2M access must be approved once at ers.usgs.gov/profile/access) | https://m2m.cr.usgs.gov/api/docs/json/ |
| Google Drive | Cloud storage | OAuth code flow (`accounts.google.com/o/oauth2/v2/auth` → `oauth2.googleapis.com/token`, localhost redirect), resumable upload `POST https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable`, scope `drive.file` | user's OAuth Desktop-app client ID/secret | https://developers.google.com/identity/protocols/oauth2/native-app |
| Microsoft Graph | OneDrive storage | Device-code flow (`login.microsoftonline.com/consumers/oauth2/v2.0/{devicecode,token}`), `POST /me/drive/root:/…:/createUploadSession` + chunked PUT, scope `Files.ReadWrite offline_access` | user's Entra app client ID (public client) | https://learn.microsoft.com/entra/identity-platform/v2-oauth2-device-code |

Verification status: the `asf_search` interfaces were verified against the
installed package. The development container's egress proxy blocks the
satellite-data hosts, so HTTP endpoints above are from the providers'
current documentation and are exercised by the `pytest -m live` suite,
which must be run on a machine with open internet.
