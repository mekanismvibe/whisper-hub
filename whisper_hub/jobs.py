"""Background transcription jobs for long recordings.

``POST /v1/audio/jobs`` accepts the same upload as ``/v1/audio/transcriptions`` but
answers ``202`` straight away with a job id. A single worker decodes jobs one at a time
in the bulk lane, so dictation from other devices keeps its own slot, and clients poll
``GET /v1/audio/jobs/{id}`` for progress instead of holding an HTTP request open past a
reverse proxy's timeout.

The audio is kept in memory only, like every other upload: a restart loses queued jobs,
and they are marked failed on the next start. Results (text and timed segments) are
stored in the database so subtitles can be fetched later.
"""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import threading
import time
from collections import deque
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse, Response

from .auth import require_admin, require_device
from .db import utc_now_iso
from .engine import TranscriptionResult
from .errors import ApiError, AudioTooLongError, DecodeError, TranscriptionCancelled
from .formats import RESPONSE_FORMATS

logger = logging.getLogger(__name__)

MAX_QUEUED_JOBS = 32
MAX_QUEUED_BYTES = 1024 * 1024 * 1024
RETENTION = timedelta(days=7)
PROGRESS_WRITE_SECONDS = 2.0
ACTIVE = ("queued", "running")


def _iso(delta: timedelta) -> str:
    from datetime import datetime, timezone

    return (datetime.now(timezone.utc) + delta).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class JobManager:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._queue: deque[str] = deque()
        self._audio: dict[str, bytes] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._progress: dict[str, float] = {}
        self._wakeup = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self.running: str | None = None
        self._last_purge = 0.0

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        lost = self.app.state.db.fail_unfinished_jobs(
            "The server restarted before this job finished. Audio is never written to disk, "
            "so upload the file again."
        )
        if lost:
            logger.warning("marked %d unfinished background job(s) as failed after a restart", lost)
        self._task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        for event in self._cancel.values():
            event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    @property
    def queued_bytes(self) -> int:
        return sum(len(data) for data in self._audio.values())

    # ------------------------------------------------------------------ submit / cancel

    async def submit(
        self,
        *,
        device_id: int,
        data: bytes,
        filename: str | None,
        prompt: str | None,
        language: str | None,
        vocabulary: str | None,
        user_agent: str | None,
    ) -> dict[str, Any]:
        if len(self._queue) >= MAX_QUEUED_JOBS or self.queued_bytes + len(data) > MAX_QUEUED_BYTES:
            raise ApiError(
                429,
                "The job queue is full. Try again when the current jobs have finished.",
                type_="server_error",
                code="queue_full",
                headers={"Retry-After": "30"},
            )
        from .app import declared_duration, _format_limit

        duration = await asyncio.to_thread(declared_duration, data)
        limit = self.app.state.config.max_audio_seconds
        if limit and duration and duration > limit:
            raise ApiError(
                413, f"The audio is longer than the {_format_limit(limit)} limit.", code="audio_too_long"
            )
        job_id = "job_" + secrets.token_urlsafe(12)
        params = {"prompt": prompt, "language": language, "vocabulary": vocabulary, "user_agent": user_agent}
        job = await asyncio.to_thread(
            self.app.state.db.create_job,
            job_id,
            device_id=device_id,
            filename=filename,
            size_bytes=len(data),
            duration_s=duration,
            params_json=json.dumps(params),
        )
        self._audio[job_id] = data
        self._cancel[job_id] = threading.Event()
        self._queue.append(job_id)
        self._wakeup.set()
        return job

    async def cancel(self, job_id: str) -> bool:
        """Cancel a queued or running job; returns False when it already finished."""
        if job_id in self._queue:
            self._queue.remove(job_id)
            self._audio.pop(job_id, None)
            self._cancel.pop(job_id, None)
            await asyncio.to_thread(
                self.app.state.db.update_job, job_id, status="cancelled", finished_at=utc_now_iso()
            )
            return True
        event = self._cancel.get(job_id)
        if event is not None and self.running == job_id:
            event.set()
            return True
        return False

    # ------------------------------------------------------------------ worker

    async def _worker(self) -> None:
        while True:
            if not self._queue:
                self._wakeup.clear()
                self._maybe_purge()
                try:
                    await asyncio.wait_for(self._wakeup.wait(), timeout=3600)
                except asyncio.TimeoutError:
                    continue
                continue
            job_id = self._queue.popleft()
            try:
                await self._run(job_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("background job crashed")
                await asyncio.to_thread(
                    self.app.state.db.update_job,
                    job_id,
                    status="failed",
                    error="Transcription failed.",
                    finished_at=utc_now_iso(),
                )
            finally:
                self.running = None
                self._audio.pop(job_id, None)
                self._cancel.pop(job_id, None)
                self._progress.pop(job_id, None)

    def _maybe_purge(self) -> None:
        now = time.monotonic()
        if now - self._last_purge < 3600:
            return
        self._last_purge = now
        try:
            self.app.state.db.purge_jobs(_iso(-RETENTION))
        except Exception:
            logger.exception("could not purge old jobs")

    async def _run(self, job_id: str) -> None:
        from .app import BULK, finish_transcript

        db = self.app.state.db
        data = self._audio.pop(job_id, None)
        job = await asyncio.to_thread(db.get_job, job_id)
        if data is None or job is None:
            return
        params = json.loads(job.get("params_json") or "{}")
        cancel = self._cancel.setdefault(job_id, threading.Event())
        self.running = job_id
        await asyncio.to_thread(db.update_job, job_id, status="running", started_at=utc_now_iso())
        last_write = time.monotonic()

        def on_segment(segment: dict[str, Any]) -> None:
            nonlocal last_write
            if cancel.is_set():
                raise TranscriptionCancelled()
            end = float(segment.get("end") or 0.0)
            self._progress[job_id] = end
            if time.monotonic() - last_write >= PROGRESS_WRITE_SECONDS:
                last_write = time.monotonic()
                db.update_job(job_id, progress_s=end)

        started = time.perf_counter()
        error: str | None = None
        status = "failed"
        result: TranscriptionResult | None = None
        try:
            async with self.app.state.limiter.slot(BULK):
                if cancel.is_set():
                    raise TranscriptionCancelled()
                result = await asyncio.to_thread(
                    self.app.state.engine.transcribe_bytes,
                    data,
                    prompt=params.get("prompt"),
                    language=params.get("language"),
                    without_timestamps=False,
                    vocabulary=params.get("vocabulary"),
                    on_segment=on_segment,
                )
        except TranscriptionCancelled:
            status, error = "cancelled", None
        except AudioTooLongError as exc:
            from .app import _format_limit

            error = f"The audio is longer than the {_format_limit(exc.limit_seconds)} limit."
        except DecodeError:
            error = "Could not decode the uploaded audio."
        except Exception as exc:
            if getattr(exc.__cause__, "whub_cancel", False):
                status, error = "cancelled", None
            else:
                logger.warning("background job failed (%s)", type(exc).__name__)
                error = "Transcription failed."
        finally:
            del data
        if result is None:
            await asyncio.to_thread(
                db.update_job, job_id, status=status, error=error, finished_at=utc_now_iso()
            )
            return
        processing_ms = int((time.perf_counter() - started) * 1000)
        row, _, _ = await finish_transcript(
            self.app, job["device_id"], result, processing_ms, "job", params.get("user_agent")
        )
        segments = [
            {"id": seg.get("id", index), "start": seg.get("start"), "end": seg.get("end"), "text": seg.get("text")}
            for index, seg in enumerate(result.segments)
        ]
        await asyncio.to_thread(
            db.update_job,
            job_id,
            status="done",
            finished_at=utc_now_iso(),
            duration_s=result.duration_s,
            progress_s=result.duration_s,
            transcription_id=row["id"] if row else None,
            text=result.text,
            result_json=json.dumps(
                {
                    "segments": segments,
                    "language": result.detected_language,
                    "language_probability": result.language_probability,
                    "task": result.task,
                    "duration": result.duration_s,
                    "model": result.model,
                },
                ensure_ascii=False,
            ),
        )

    # ------------------------------------------------------------------ payloads

    def payload(self, job: dict[str, Any]) -> dict[str, Any]:
        status = job["status"]
        processed = job.get("progress_s") or 0.0
        if status == "running":
            processed = max(processed, self._progress.get(job["id"], 0.0))
        duration = job.get("duration_s")
        progress: float | None = None
        if status == "done":
            progress = 1.0
        elif duration:
            progress = round(min(processed / duration, 0.99), 3)
        position = None
        if status == "queued" and job["id"] in self._queue:
            position = list(self._queue).index(job["id"]) + 1
        item: dict[str, Any] = {
            "id": job["id"],
            "object": "audio.transcription.job",
            "status": status,
            "created_at": job["created_at"],
            "started_at": job.get("started_at"),
            "finished_at": job.get("finished_at"),
            "filename": job.get("filename"),
            "size_bytes": job.get("size_bytes"),
            "duration": duration,
            "processed_seconds": round(processed, 1) if processed else 0.0,
            "progress": progress,
            "queue_position": position,
            "error": job.get("error"),
            "transcription_id": job.get("transcription_id"),
            "device": {"id": job.get("device_id"), "name": job.get("device_name")},
        }
        if status == "done":
            item["text"] = job.get("text") or ""
        return item


def _result(job: dict[str, Any]) -> TranscriptionResult:
    stored = json.loads(job.get("result_json") or "{}")
    return TranscriptionResult(
        text=job.get("text") or "",
        detected_language=stored.get("language") or "en",
        language_probability=stored.get("language_probability"),
        task=stored.get("task") or "transcribe",
        duration_s=stored.get("duration"),
        segments=stored.get("segments") or [],
        model=stored.get("model") or "",
    )


def _result_response(job: dict[str, Any], response_format: str) -> Response:
    from .app import _audio_response

    if job["status"] != "done":
        raise ApiError(409, f"The job is {job['status']}, not done.", code="job_not_finished")
    fmt = (response_format or "json").strip().lower()
    if fmt not in RESPONSE_FORMATS:
        raise ApiError(
            400,
            f"Unsupported response_format '{fmt}'. Use one of: {', '.join(sorted(RESPONSE_FORMATS))}.",
            code="invalid_response_format",
        )
    row = {"id": job["transcription_id"]} if job.get("transcription_id") else None
    return _audio_response(_result(job), fmt, row, "transcriptions")


def register(app: FastAPI) -> None:
    async def _upload(request: Request, device_id: int, vocabulary: str | None) -> JSONResponse:
        from .app import _normalize_language, _read_audio_form

        data, fields = await _read_audio_form(request)
        form = await request.form()
        upload = form.get("file")
        filename = getattr(upload, "filename", None)
        job = await request.app.state.jobs.submit(
            device_id=device_id,
            data=data,
            filename=filename,
            prompt=fields.get("prompt"),
            language=_normalize_language(fields.get("language")),
            vocabulary=vocabulary,
            user_agent=request.headers.get("user-agent"),
        )
        return JSONResponse(request.app.state.jobs.payload(job), status_code=202)

    def _own(request: Request, job_id: str, device_id: int | None) -> dict[str, Any]:
        job = request.app.state.db.get_job(job_id)
        if job is None or (device_id is not None and job["device_id"] != device_id):
            raise ApiError(404, "Job not found.", code="not_found")
        return job

    # -------------------------------------------------------------- device API

    @app.post("/v1/audio/jobs")
    async def create_job(request: Request, device: dict[str, Any] = Depends(require_device)) -> JSONResponse:
        from .app import _device_vocabulary

        return await _upload(request, device["id"], _device_vocabulary(request, device))

    @app.get("/v1/audio/jobs")
    async def list_jobs(request: Request, device: dict[str, Any] = Depends(require_device)) -> dict[str, Any]:
        jobs = request.app.state.db.list_jobs(device_id=device["id"], limit=50)
        return {"object": "list", "data": [request.app.state.jobs.payload(job) for job in jobs]}

    @app.get("/v1/audio/jobs/{job_id}")
    async def get_job(request: Request, job_id: str, device: dict[str, Any] = Depends(require_device)) -> dict[str, Any]:
        return request.app.state.jobs.payload(_own(request, job_id, device["id"]))

    @app.get("/v1/audio/jobs/{job_id}/result")
    async def get_job_result(
        request: Request, job_id: str, device: dict[str, Any] = Depends(require_device)
    ) -> Response:
        job = _own(request, job_id, device["id"])
        return _result_response(job, request.query_params.get("response_format") or "json")

    @app.delete("/v1/audio/jobs/{job_id}")
    async def delete_job(request: Request, job_id: str, device: dict[str, Any] = Depends(require_device)) -> dict[str, Any]:
        job = _own(request, job_id, device["id"])
        return await _cancel_or_delete(request, job)

    async def _cancel_or_delete(request: Request, job: dict[str, Any]) -> dict[str, Any]:
        if job["status"] in ACTIVE:
            await request.app.state.jobs.cancel(job["id"])
            return {"id": job["id"], "cancelled": True}
        await asyncio.to_thread(request.app.state.db.delete_job, job["id"])
        return {"id": job["id"], "deleted": True}

    # -------------------------------------------------------------- dashboard API

    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

    @admin.get("/jobs")
    async def admin_jobs(request: Request) -> dict[str, Any]:
        jobs = request.app.state.db.list_jobs(limit=50)
        manager: JobManager = request.app.state.jobs
        return {
            "jobs": [manager.payload(job) for job in jobs],
            "queued": len(manager._queue),
            "running": manager.running,
        }

    @admin.post("/jobs")
    async def admin_create_job(request: Request) -> JSONResponse:
        vocabulary = request.app.state.dictionary.hints(request.app.state.config.default_vocabulary)
        return await _upload(request, request.app.state.web_device_id, vocabulary)

    @admin.get("/jobs/{job_id}/result")
    async def admin_job_result(request: Request, job_id: str) -> Response:
        job = _own(request, job_id, None)
        return _result_response(job, request.query_params.get("response_format") or "json")

    @admin.delete("/jobs/{job_id}")
    async def admin_delete_job(request: Request, job_id: str) -> dict[str, Any]:
        return await _cancel_or_delete(request, _own(request, job_id, None))

    app.include_router(admin)
