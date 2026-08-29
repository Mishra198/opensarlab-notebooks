"""Background job manager.

Downloads and uploads run in worker threads so the dashboard stays responsive.
Job state is kept in memory (this is a single-user local server); the catalog
records the durable outcome.
"""

import threading
import traceback
import uuid
from datetime import datetime, timezone


class Job:
    def __init__(self, kind: str, label: str):
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        self.label = label
        self.status = "queued"        # queued | running | done | error
        self.progress = 0.0           # 0..1
        self.message = ""
        self.error: str | None = None
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.result: dict | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "kind": self.kind, "label": self.label,
            "status": self.status, "progress": round(self.progress, 3),
            "message": self.message, "error": self.error,
            "created_at": self.created_at, "result": self.result,
        }


class JobManager:
    MAX_JOBS_KEPT = 200

    def __init__(self):
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def submit(self, kind: str, label: str, target, *args) -> Job:
        """Run target(job, *args) in a daemon thread and track it."""
        job = Job(kind, label)
        with self._lock:
            self._jobs[job.id] = job
            self._trim()

        def _run():
            job.status = "running"
            try:
                target(job, *args)
                if job.status != "error":
                    job.status = "done"
                    job.progress = 1.0
            except Exception as exc:
                job.status = "error"
                job.error = f"{type(exc).__name__}: {exc}"
                job.message = traceback.format_exc(limit=3)

        threading.Thread(target=_run, daemon=True).start()
        return job

    def _trim(self):
        finished = [j for j in self._jobs.values() if j.status in ("done", "error")]
        excess = len(self._jobs) - self.MAX_JOBS_KEPT
        for j in sorted(finished, key=lambda j: j.created_at)[:max(0, excess)]:
            self._jobs.pop(j.id, None)

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def list(self) -> list[dict]:
        with self._lock:
            return [j.to_dict() for j in
                    sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)]


jobs = JobManager()
