import queue
import secrets
import threading
import time
from pathlib import Path

from .github_uploader import GitHubUploader, UploadError


class QueueFullError(Exception):
    pass


class UploadQueue:
    """Загрузки складываются в очередь, фоновый воркер исполняет их по порядку.
    Клиент получает job_id и опрашивает статус."""

    JOB_TTL = 3600
    MAX_JOBS = 500

    def __init__(self, uploader: GitHubUploader, max_pending: int):
        self._uploader = uploader
        self._max_pending = max_pending
        self._queue: queue.Queue = queue.Queue()
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        threading.Thread(target=self._worker, daemon=True, name="upload-worker").start()

    def submit(self, image_path: str, filename: str) -> str:
        with self._lock:
            self._purge()
            pending = sum(1 for j in self._jobs.values() if j["status"] in ("queued", "running"))
            if pending >= self._max_pending:
                raise QueueFullError("Очередь переполнена, попробуйте позже")
            job_id = secrets.token_urlsafe(12)
            self._jobs[job_id] = {
                "id": job_id, "status": "queued", "filename": None,
                "url": None, "error": None, "finished_at": None,
            }
        self._queue.put((job_id, image_path, filename))
        return job_id

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _worker(self) -> None:
        while True:
            job_id, image_path, filename = self._queue.get()
            self._set(job_id, status="running")
            try:
                result = self._uploader.upload(image_path, filename)
                self._set(job_id, status="done", url=result.url, filename=result.filename)
            except UploadError as err:
                self._set(job_id, status="error", error=str(err))
            except Exception as err:  # воркер не должен умирать
                self._set(job_id, status="error", error=f"Внутренняя ошибка: {err}")
            finally:
                Path(image_path).unlink(missing_ok=True)
                self._queue.task_done()

    def _set(self, job_id: str, **fields) -> None:
        with self._lock:
            self._jobs[job_id].update(fields)
            if fields.get("status") in ("done", "error"):
                self._jobs[job_id]["finished_at"] = time.time()

    def _purge(self) -> None:
        now = time.time()
        stale = [i for i, j in self._jobs.items()
                 if j["finished_at"] and now - j["finished_at"] > self.JOB_TTL]
        for job_id in stale:
            del self._jobs[job_id]
        if len(self._jobs) > self.MAX_JOBS:
            for job_id in list(self._jobs)[:len(self._jobs) - self.MAX_JOBS]:
                del self._jobs[job_id]
