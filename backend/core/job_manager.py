"""Thread-safe background job manager with progress tracking and cancellation."""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any, Callable, Optional


class JobContext:
    """Passed to background worker functions to report progress and check cancellation."""

    def __init__(self, job_id: str, manager: "JobManager"):
        self.job_id = job_id
        self._manager = manager
        self.cancel_event = threading.Event()

    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def update(self, progress: float, message: str = "", processed: int = 0, total: int = 0) -> None:
        self._manager._update_job(
            self.job_id,
            progress=max(0.0, min(100.0, float(progress))),
            message=message,
            processed=processed,
            total=total,
        )


class JobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._contexts: dict[str, JobContext] = {}

    def start_job(self, job_type: str, target: Callable[[JobContext], Any]) -> str:
        job_id = uuid.uuid4().hex[:12]
        ctx = JobContext(job_id, self)
        record = {
            "id": job_id,
            "type": job_type,
            "status": "running",
            "progress": 0.0,
            "message": "Starting...",
            "processed": 0,
            "total": 0,
            "result": None,
            "error": None,
            "started_at": time.time(),
            "finished_at": None,
        }
        with self._lock:
            self._jobs[job_id] = record
            self._contexts[job_id] = ctx

        def _runner() -> None:
            try:
                result = target(ctx)
                with self._lock:
                    if ctx.is_cancelled():
                        record["status"] = "cancelled"
                        record["message"] = "Operation cancelled by user."
                    else:
                        record["status"] = "completed"
                        record["progress"] = 100.0
                        if not record["message"] or record["message"] == "Starting...":
                            record["message"] = "Completed successfully."
                    record["result"] = result
                    record["finished_at"] = time.time()
            except Exception as exc:
                with self._lock:
                    record["status"] = "cancelled" if ctx.is_cancelled() else "failed"
                    record["error"] = str(exc)
                    record["message"] = str(exc)
                    record["finished_at"] = time.time()
            finally:
                self._prune_old_jobs()

        thread = threading.Thread(target=_runner, name=f"fs-job-{job_id}", daemon=True)
        thread.start()
        return job_id

    def _update_job(
        self,
        job_id: str,
        progress: float,
        message: str,
        processed: int,
        total: int,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job["status"] == "running":
                job["progress"] = round(progress, 1)
                if message:
                    job["message"] = message
                job["processed"] = processed
                job["total"] = total

    def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            ctx = self._contexts.get(job_id)
            job = self._jobs.get(job_id)
            if not ctx or not job:
                return False
            if job["status"] != "running":
                return False
            ctx.cancel_event.set()
            job["message"] = "Cancelling..."
            return True

    def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            items = sorted(self._jobs.values(), key=lambda j: j["started_at"], reverse=True)
            return [dict(j) for j in items[:limit]]

    def _prune_old_jobs(self) -> None:
        with self._lock:
            if len(self._jobs) <= 60:
                return
            finished = [
                (k, v["finished_at"] or 0)
                for k, v in self._jobs.items()
                if v["status"] != "running"
            ]
            finished.sort(key=lambda x: x[1])
            for k, _ in finished[: max(0, len(self._jobs) - 40)]:
                self._jobs.pop(k, None)
                self._contexts.pop(k, None)


job_manager = JobManager()
