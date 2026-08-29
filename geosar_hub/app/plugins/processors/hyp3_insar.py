"""SAR processing via ASF HyP3 — NASA's free on-demand cloud processing.

Instead of processing interferograms locally (which needs ISCE2/SNAP and a
big machine), jobs are submitted to HyP3 with the Earthdata login and the
finished GeoTIFFs are downloaded. Supported here:
  - INSAR_GAMMA:  InSAR/DInSAR pair -> interferogram, coherence, unwrapped
                  phase, LOS displacement
  - RTC_GAMMA:    radiometrically terrain corrected backscatter with
                  polarization choice (VV, VH, HH, HV, dual-pol)

SDK reference: https://hyp3-docs.asf.alaska.edu/using/sdk/
"""

from pathlib import Path

import hyp3_sdk

from app.core.registry import PluginInfo
from app.plugins.datasources.sentinel1 import EARTHDATA_REQ


def _client(credentials) -> "hyp3_sdk.HyP3":
    creds = credentials.get("earthdata")
    if not creds:
        raise PermissionError(
            "HyP3 processing needs NASA Earthdata credentials. Add them in Settings.")
    return hyp3_sdk.HyP3(username=creds["username"], password=creds["password"])


class Hyp3Processor:
    def info(self) -> PluginInfo:
        return PluginInfo(
            id="hyp3",
            name="ASF HyP3 (InSAR / DInSAR / RTC)",
            kind="processor",
            phase=3,
            description="On-demand cloud SAR processing: interferograms, coherence, "
                        "displacement, and RTC backscatter with polarization choice.",
            credential_requirements=[EARTHDATA_REQ],
        )

    def submit(self, params: dict, credentials) -> dict:
        hyp3 = _client(credentials)
        job_type = params.get("job_type", "INSAR_GAMMA")
        if job_type == "INSAR_GAMMA":
            job = hyp3.submit_insar_job(
                granule1=params["reference"], granule2=params["secondary"],
                name=params.get("name", "geosar-insar"),
                include_los_displacement=True, include_look_vectors=True)
        elif job_type == "RTC_GAMMA":
            job = hyp3.submit_rtc_job(
                granule=params["granule"], name=params.get("name", "geosar-rtc"))
        else:
            raise ValueError(f"Unsupported HyP3 job type: {job_type}")
        return {"job_id": job.job_id, "job_type": job_type}

    def status(self, job_ref: dict, credentials) -> dict:
        hyp3 = _client(credentials)
        job = hyp3.get_job_by_id(job_ref["job_id"])
        return {"job_id": job.job_id, "status": job.status_code,
                "succeeded": job.succeeded(), "running": job.running()}

    def fetch(self, job_ref: dict, dest_dir: Path, credentials, progress) -> list[Path]:
        hyp3 = _client(credentials)
        job = hyp3.get_job_by_id(job_ref["job_id"])
        if not job.succeeded():
            raise RuntimeError(f"HyP3 job {job.job_id} is not finished (status {job.status_code}).")
        progress(0.1, "Downloading HyP3 products")
        files = job.download_files(location=str(dest_dir))
        progress(1.0, "HyP3 products downloaded")
        return [Path(f) for f in files]


PLUGIN = Hyp3Processor()
