"""FastAPI application: OpenAI-compatible audio API, admin API, pairing pages and SPA."""

from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import logging
import secrets
import socket
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlparse
from typing import Any

import segno
import uvicorn
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartParser
from starlette.middleware.gzip import GZipMiddleware

from . import __version__, catalog, cuda, dictionary, forwarding, hardware, live, notes, webapp
from . import jobs as jobs_module
from .forwarding import Forwarder
from .jobs import JobManager
from .cleanup import APPLIED as CLEANUP_APPLIED
from .cleanup import FAILED as CLEANUP_FAILED
from .cleanup import OFF as CLEANUP_OFF
from .cleanup import WARN_NOT_CONFIGURED, WARN_UNKNOWN_PROFILE, CleanupOutcome, TextCleaner
from .options import RequestOptions, parse_request_options
from .auth import (
    LoginLimiter,
    constant_time_equals,
    display_prefix,
    generate_device_key,
    hash_device_key,
    hash_password,
    require_admin,
    require_device,
    validate_new_password,
    verify_password,
)
from .config import DEVICE_KINDS, Config
from .db import Database, decode_cursor, encode_cursor
from .engine import EngineProtocol, TranscriptionResult, WhisperEngine
from .languages import LANGUAGE_NAMES
from .errors import (
    ApiError,
    AudioTooLongError,
    DecodeError,
    EngineBusyError,
    PayloadTooLarge,
    TranscriptionCancelled,
)
from .formats import RESPONSE_FORMATS, render_srt, render_vtt, verbose_json
from .guides import guides_for_setup, setup_payload
from .manager import EngineManager
from .middleware import UPLOAD_PATHS, BodyLimitMiddleware, RotatingSessionMiddleware
from .pages import render_error_page, render_pair_page, render_setup_page
from .settings import ENGINE_RELOAD_FIELDS, EnvLockedError, SettingsError, SettingsStore

logger = logging.getLogger("whisper_hub")

STATIC_DIR = Path(__file__).parent / "static"
# Content hashes in the asset URLs let the browser keep app.js/style.css without a
# revalidation round trip. They are computed on restart; a deploy restarts the app.
ASSET_VERSIONS = {
    f"/static/{name}": hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:12]
    for name in ("app.js", "style.css", "live/live.js", "live/live.css")
}
INDEX_HTML = (STATIC_DIR / "index.html").read_text(encoding="utf-8").replace(
    "__APP_VERSION__", ASSET_VERSIONS["/static/app.js"]
).replace("__STYLE_VERSION__", ASSET_VERSIONS["/static/style.css"])
INDEX_ETAG = '"' + hashlib.sha256(INDEX_HTML.encode("utf-8")).hexdigest()[:32] + '"'
PAIRING_TTL = timedelta(minutes=15)


# --------------------------------------------------------------------------- helpers


def _utc_iso(delta: timedelta = timedelta(0)) -> str:
    return (datetime.now(timezone.utc) + delta).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _base_url(request: Request) -> str:
    configured = request.app.state.config.public_url
    if configured:
        return configured
    return str(request.base_url).rstrip("/")


def _client_ip(request: Request) -> str:
    """The peer address; uvicorn already applies X-Forwarded-For for trusted proxies."""
    return request.client.host if request.client else "unknown"


def _clean_vocabulary(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ApiError(400, "Vocabulary must be text.", code="invalid_vocabulary")
    vocabulary = " ".join(value.split())
    if len(vocabulary) > 1000:
        raise ApiError(400, "Vocabulary must be 1000 characters or fewer.", code="invalid_vocabulary")
    return vocabulary


def _format_limit(seconds: float) -> str:
    if seconds >= 120:
        minutes = seconds / 60
        if minutes == int(minutes):
            return f"{int(minutes)} minute" if minutes == 1 else f"{int(minutes)} minutes"
        return f"{minutes:.1f} minutes"
    whole = int(seconds)
    return f"{whole} second" if whole == 1 else f"{whole} seconds"


def _device_vocabulary(request: Request, device: dict[str, Any]) -> str | None:
    """The device's own words (or the hub-wide default) plus the shared dictionary."""
    vocabulary = (device.get("vocabulary") or "").strip()
    return request.app.state.dictionary.hints(vocabulary or request.app.state.config.default_vocabulary)


async def _cached_stats(request: Request) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Database totals and the device list, refreshed at most every 10 seconds.

    The dashboard polls this every 10 s and the totals scan the transcript table, so
    the result is cached and computed off the event loop.
    """
    cache: dict[str, Any] = request.app.state.stats_cache
    now = time.monotonic()
    if cache["value"] is not None and now - cache["at"] < 10.0:
        return cache["value"]
    db_ = request.app.state.db

    def load() -> tuple[dict[str, Any], list[dict[str, Any]]]:
        return db_.stats(), db_.list_devices()

    value = await asyncio.to_thread(load)
    cache["value"] = value
    cache["at"] = now
    return value


def _cleaner(app: Any) -> TextCleaner:
    """The cleaner for the current settings, rebuilt after a settings change."""
    if isinstance(app, Request):
        app = app.app
    config = app.state.config
    cleaner: TextCleaner | None = getattr(app.state, "cleaner", None)
    if cleaner is None or cleaner.config is not config:
        cleaner = TextCleaner(config)
        app.state.cleaner = cleaner
    return cleaner


async def _clean_text(request: Request, text: str) -> CleanupOutcome:
    return await _cleaner(request.app).clean(text)


def hub_url(app: Any) -> str | None:
    config = app.state.config
    return config.https_url or config.public_url or None


async def finish_transcript(
    app: Any,
    device_id: int,
    result: TranscriptionResult,
    processing_ms: int,
    endpoint: str,
    user_agent: str | None = None,
    options: RequestOptions | None = None,
) -> tuple[dict[str, Any] | None, CleanupOutcome, str | None]:
    """Clean up, store and forward a finished transcript.

    Returns the stored row (None when there was no text, storing failed or the request
    asked not to save), the cleanup outcome and the original text when cleanup ran.
    ``result.text`` becomes the cleaned text. ``options`` carries a request's own
    cleanup choice and note fields.
    """
    options = options or RequestOptions()
    words = app.state.dictionary
    words.apply_result(result)
    raw_text = result.text
    cleanup = await _cleaner(app).clean(
        raw_text, mode=options.cleanup, profile=options.cleanup_profile, words=words.hints(None)
    )
    if cleanup.text != raw_text:
        # The cleanup model may have respelled a word.
        result.text = words.apply(cleanup.text)
    original = raw_text if cleanup.status in {CLEANUP_APPLIED, CLEANUP_FAILED} else None
    if not options.save:
        return None, cleanup, original
    row = await store_transcription(
        app,
        device_id,
        result,
        processing_ms,
        endpoint,
        cleanup,
        original,
        user_agent,
        note=options.note_fields(),
    )
    return row, cleanup, original


WARNING_MESSAGES = {
    WARN_UNKNOWN_PROFILE: "Unknown cleanup profile; the hub's default cleanup setting was used.",
    WARN_NOT_CONFIGURED: "Text cleanup is not set up on this hub, so it was skipped.",
}


def _wants_json(request: Request) -> bool:
    if request.query_params.get("format", "").lower() == "json":
        return True
    accept = request.headers.get("accept", "").lower()
    return "application/json" in accept and "text/html" not in accept


async def _json_body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except PayloadTooLarge:
        raise
    except Exception:
        raise ApiError(400, "Request body must be valid JSON.", code="invalid_json") from None
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.", code="invalid_json")
    return payload


def _clean_name(value: Any) -> str:
    if not isinstance(value, str):
        raise ApiError(400, "Device name is required.", code="invalid_name")
    name = " ".join(value.split())
    if not name:
        raise ApiError(400, "Device name is required.", code="invalid_name")
    if len(name) > 80:
        raise ApiError(400, "Device name must be 80 characters or fewer.", code="invalid_name")
    return name


def _clean_kind(value: Any, *, default: str = "other") -> str:
    if value is None:
        return default
    if not isinstance(value, str) or value not in DEVICE_KINDS:
        raise ApiError(400, f"Device kind must be one of: {', '.join(DEVICE_KINDS)}.", code="invalid_kind")
    return value


def _device_payload(device: dict[str, Any]) -> dict[str, Any]:
    preview = (device.get("last_text") or "").strip()
    if len(preview) > 200:
        preview = preview[:200].rstrip() + "…"
    return {
        "id": device["id"],
        "name": device["name"],
        "display_name": device["display_name"],
        "kind": device["kind"],
        "status": device["status"],
        "builtin": bool(device["builtin"]),
        "deleted": bool(device["deleted"]),
        "has_key": bool(device.get("has_key")),
        "key_prefix": device.get("key_prefix"),
        "created_at": device["created_at"],
        "activated_at": device.get("activated_at"),
        "revoked_at": device.get("revoked_at"),
        "last_seen_at": device.get("last_seen_at"),
        "last_ip": device.get("last_ip"),
        "last_user_agent": device.get("last_user_agent"),
        "transcription_count": device.get("transcription_count", 0),
        "audio_seconds": round(float(device.get("audio_seconds") or 0), 1),
        "vocabulary": device.get("vocabulary") or "",
        "last_transcription_at": device.get("last_transcription_at"),
        "last_text_preview": preview,
        "last_language": device.get("last_language"),
        "last_task": device.get("last_task"),
    }


def _pairing_payload(request: Request, code: str, expires_at: str) -> dict[str, Any]:
    url = f"{_base_url(request)}/pair/{code}"
    svg = segno.make(url, error="m").svg_inline(scale=4, border=2, dark="#111827", light="#ffffff")
    return {"code": code, "url": url, "expires_at": expires_at, "qr_svg": svg}


def _new_pairing(request: Request, device_id: int) -> dict[str, Any]:
    code = secrets.token_urlsafe(16)
    expires_at = _utc_iso(PAIRING_TTL)
    request.app.state.db.create_pairing_code(device_id, hash_device_key(code), expires_at)
    return _pairing_payload(request, code, expires_at)


def _human_expiry(value: str) -> str:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
        return parsed.strftime("%H:%M UTC on %d %b")
    except ValueError:
        return value


async def _read_audio_form(request: Request) -> tuple[bytes, dict[str, str]]:
    """Parse a multipart upload entirely in memory and close every spooled file."""
    try:
        form = await request.form()
    except PayloadTooLarge:
        raise
    except Exception as exc:
        raise ApiError(400, "Could not parse the multipart upload.", code="invalid_multipart") from exc
    try:
        file = form.get("file")
        fields = {key: value for key, value in form.multi_items() if isinstance(value, str)}
        if not isinstance(file, UploadFile):
            raise ApiError(
                400,
                "Missing required 'file' field. Send the audio as multipart form data.",
                code="missing_file",
            )
        data = await file.read()
    finally:
        for _, value in form.multi_items():
            if isinstance(value, UploadFile):
                try:
                    await value.close()
                except Exception:  # pragma: no cover - already closed
                    pass
    limit = request.app.state.config.max_upload_bytes
    if len(data) > limit:
        raise ApiError(
            413,
            f"Upload exceeds the {request.app.state.config.max_upload_mb} MB limit.",
            code="payload_too_large",
        )
    if not data:
        raise ApiError(400, "The uploaded file is empty.", code="empty_file")
    return data, fields


def _flag(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _history_filters(request: Request) -> dict[str, Any]:
    """device_id / q / starred / tag query parameters shared by the list and the export."""
    params = request.query_params
    device_id: int | None = None
    if params.get("device_id"):
        try:
            device_id = int(params["device_id"])
        except ValueError:
            raise ApiError(400, "device_id must be an integer.", code="invalid_device_id") from None
    return {
        "device_id": device_id,
        "q": params.get("q") or None,
        "starred": _flag(params.get("starred")),
        "tag": (params.get("tag") or "").strip() or None,
    }


def _normalize_language(value: str | None) -> str | None:
    if not value:
        return None
    base = value.strip().lower().replace("_", "-").split("-")[0]
    # Only codes Whisper knows; anything else ("eng", "xx") would make inference fail.
    if base in LANGUAGE_NAMES:
        return base
    by_name = {name: code for code, name in LANGUAGE_NAMES.items()}
    return by_name.get(value.strip().lower())


INTERACTIVE = "interactive"
BULK = "bulk"
# Clips up to this long count as dictation; anything longer (and every background job)
# runs in the bulk lane so it cannot hold up the next short note.
LONG_AUDIO_SECONDS = 120.0
# Used when a container declares no duration (e.g. MediaRecorder WebM).
LONG_AUDIO_BYTES = 8 * 1024 * 1024


class InferenceLimiter:
    """Concurrency caps for model calls, in two lanes, resizable while requests run.

    The interactive lane (dictation, live partials) gets ``limit`` slots. Long audio
    and background jobs share one extra bulk slot instead of queueing in front of
    dictation. CTranslate2 serves concurrent calls one 30-second window at a time, so a
    short clip waits for at most one window of a long file rather than the whole file.
    """

    def __init__(self, limit: int, bulk_limit: int = 1) -> None:
        self.limit = limit
        self.bulk_limit = bulk_limit
        self.active = 0
        self.bulk_active = 0
        self.admitted = 0
        self._cond = asyncio.Condition()

    @asynccontextmanager
    async def slot(self, lane: str = INTERACTIVE):
        bulk = lane == BULK
        async with self._cond:
            if bulk:
                await self._cond.wait_for(lambda: self.bulk_active < self.bulk_limit)
                self.bulk_active += 1
            else:
                await self._cond.wait_for(lambda: self.active < self.limit)
                self.active += 1
        try:
            yield
        finally:
            async with self._cond:
                if bulk:
                    self.bulk_active -= 1
                else:
                    self.active -= 1
                self._cond.notify_all()

    async def resize(self, limit: int) -> None:
        async with self._cond:
            self.limit = limit
            self._cond.notify_all()


@asynccontextmanager
async def _admission(request: Request):
    """Bound how many uploads may sit in memory waiting for the model."""
    limiter: InferenceLimiter = request.app.state.limiter
    cap = max(4, 4 * limiter.limit)
    if limiter.admitted >= cap:
        raise ApiError(
            503,
            "The server is busy with other transcriptions. Try again in a moment.",
            type_="server_error",
            code="server_busy",
            headers={"Retry-After": "5"},
        )
    limiter.admitted += 1
    try:
        yield
    finally:
        limiter.admitted -= 1


def declared_duration(data: bytes) -> float | None:
    """The container's declared duration in seconds, read from its header only."""
    try:
        import av

        with av.open(io.BytesIO(data), mode="r", metadata_errors="ignore") as container:
            duration = getattr(container, "duration", None)
            return duration / 1_000_000 if duration else None
    except Exception:
        return None


async def _lane_for(data: bytes) -> str:
    duration = await asyncio.to_thread(declared_duration, data)
    if duration is not None:
        return BULK if duration > LONG_AUDIO_SECONDS else INTERACTIVE
    return BULK if len(data) > LONG_AUDIO_BYTES else INTERACTIVE


async def _transcribe(
    request: Request,
    data: bytes,
    *,
    prompt: str | None,
    language: str | None,
    without_timestamps: bool = False,
    vocabulary: str | None = None,
    on_segment: Any = None,
) -> tuple[TranscriptionResult, int]:
    started = time.perf_counter()
    lane = await _lane_for(data)
    try:
        async with request.app.state.limiter.slot(lane):
            if await request.is_disconnected():
                # Nobody is waiting for this text any more; don't spend GPU time on it.
                raise ApiError(400, "The client disconnected.", code="client_disconnected")
            kwargs: dict[str, Any] = {}
            if on_segment is not None:
                kwargs["on_segment"] = on_segment
            result = await asyncio.to_thread(
                request.app.state.engine.transcribe_bytes,
                data,
                prompt=prompt,
                language=language,
                without_timestamps=without_timestamps,
                vocabulary=vocabulary,
                **kwargs,
            )
    except ApiError:
        raise
    except TranscriptionCancelled:
        raise ApiError(400, "The client disconnected.", code="client_disconnected") from None
    except AudioTooLongError as exc:
        raise ApiError(
            413,
            f"The audio is longer than the {_format_limit(exc.limit_seconds)} limit.",
            code="audio_too_long",
        ) from None
    except DecodeError:
        raise ApiError(400, "Could not decode the uploaded audio.", code="invalid_audio") from None
    except EngineBusyError:
        logger.exception("inference failed")
        raise ApiError(500, "Transcription failed.", type_="server_error", code="inference_failed") from None
    except Exception:
        logger.exception("unexpected inference failure")
        raise ApiError(500, "Transcription failed.", type_="server_error", code="inference_failed") from None
    finally:
        del data
    processing_ms = int((time.perf_counter() - started) * 1000)
    return result, processing_ms


async def store_transcription(
    app: Any,
    device_id: int,
    result: TranscriptionResult,
    processing_ms: int,
    endpoint: str,
    cleanup: CleanupOutcome | None = None,
    raw_text: str | None = None,
    user_agent: str | None = None,
    note: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not result.text.strip():
        return None
    active = cleanup is not None and cleanup.status != CLEANUP_OFF
    try:
        # The insert is a short write, but it shares the database with exports and
        # history reads: keep its busy wait off the event loop.
        row = await asyncio.to_thread(
            app.state.db.insert_transcription,
            device_id=device_id,
            text=result.text,
            raw_text=raw_text,
            detected_language=result.detected_language,
            language_probability=result.language_probability,
            task=result.task,
            audio_duration_s=result.duration_s,
            processing_ms=processing_ms,
            model=result.model or app.state.config.model,
            endpoint=endpoint,
            client_user_agent=user_agent,
            cleanup_status=cleanup.status if active else None,
            cleanup_model=cleanup.model if active else None,
            cleanup_ms=cleanup.ms if active else None,
        )
    except sqlite3.Error as exc:
        # The caller still gets its text; only the history entry is lost.
        logger.error("could not store a transcription (%s)", type(exc).__name__)
        return None
    if row is not None and note:
        # Title, tags and star go on before forwarding, so destinations see them too.
        try:
            row = await asyncio.to_thread(app.state.db.update_transcription, row["id"], **note) or row
        except sqlite3.Error as exc:
            logger.error("could not set note fields on a transcription (%s)", type(exc).__name__)
    forwarder = getattr(app.state, "forwarder", None)
    if row is not None and forwarder is not None:
        forwarder.dispatch(row, hub_url(app))
    return row


async def _store(
    request: Request,
    device_id: int,
    result: TranscriptionResult,
    processing_ms: int,
    endpoint: str,
    cleanup: CleanupOutcome | None = None,
    raw_text: str | None = None,
) -> dict[str, Any] | None:
    return await store_transcription(
        request.app,
        device_id,
        result,
        processing_ms,
        endpoint,
        cleanup,
        raw_text,
        request.headers.get("user-agent"),
    )


def _response_headers(
    result: TranscriptionResult, row: dict[str, Any] | None, cleanup: CleanupOutcome | None = None
) -> dict[str, str]:
    headers = {
        "X-Whub-Detected-Language": result.detected_language or "",
        "X-Whub-Task": result.task,
    }
    if row is not None:
        headers["X-Whub-Transcription-Id"] = str(row["id"])
    if cleanup is not None and cleanup.status != CLEANUP_OFF:
        headers["X-Whub-Cleanup"] = cleanup.status
    if cleanup is not None and cleanup.warning:
        headers["X-Whub-Warning"] = cleanup.warning
    return headers


def _audio_response(
    result: TranscriptionResult,
    response_format: str,
    row: dict[str, Any] | None,
    endpoint: str = "",
    cleanup: CleanupOutcome | None = None,
    raw_text: str | None = None,
) -> Response:
    headers = _response_headers(result, row, cleanup)
    if response_format == "json":
        # OpenAI clients read ``text`` and ignore the rest. The extra keys serve clients
        # such as Apple Shortcuts, which cannot read response headers: the note id for
        # follow-up edits and the transcript as decoded, before cleanup.
        body: dict[str, Any] = {
            "text": result.text,
            "id": row["id"] if row is not None else None,
            "raw_text": raw_text if raw_text is not None else result.text,
            "cleanup": cleanup.status if cleanup is not None else CLEANUP_OFF,
        }
        if cleanup is not None and cleanup.warning:
            body["warnings"] = [WARNING_MESSAGES.get(cleanup.warning, cleanup.warning)]
        return JSONResponse(body, headers=headers)
    if response_format == "text":
        return Response(result.text, media_type="text/plain; charset=utf-8", headers=headers)
    if response_format == "verbose_json":
        return JSONResponse(verbose_json(result, translation=endpoint == "translations"), headers=headers)
    if response_format == "srt":
        return Response(render_srt(result), media_type="application/x-subrip; charset=utf-8", headers=headers)
    if response_format == "vtt":
        return Response(render_vtt(result), media_type="text/vtt; charset=utf-8", headers=headers)
    raise ApiError(400, f"Unsupported response_format: {response_format}", code="invalid_response_format")


def _ensure_web_device(db: Database) -> dict[str, Any]:
    device = db.get_builtin_device("web")
    if device is None:
        device = db.create_device("Web dashboard", "web", builtin=True)
        db.activate_without_key(device["id"])
        device = db.get_device(device["id"]) or device
    return device


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def _load_session_secret(data_dir: Path) -> str:
    path = data_dir / "session_secret"
    try:
        secret = path.read_text(encoding="utf-8").strip()
        if secret:
            return secret
    except FileNotFoundError:
        pass
    secret = secrets.token_urlsafe(48)
    _write_private(path, secret + "\n")
    return secret


def _password_matches(app: FastAPI, password: str) -> bool:
    expected = app.state.config.admin_password
    if expected:
        return constant_time_equals(password, expected)
    stored = app.state.db.get_setting("admin_password_hash")
    return bool(stored) and verify_password(password, stored or "")


def _rotate_session_secret(data_dir: Path) -> str:
    secret = secrets.token_urlsafe(48)
    _write_private(data_dir / "session_secret", secret + "\n")
    return secret


def _migrate_legacy_password(db: Database, data_dir: Path, config: Config) -> bool:
    """Move a pre-settings password file into the database, keeping it usable."""
    if config.admin_password or db.get_setting("admin_password_hash"):
        return False
    path = data_dir / "admin_password"
    try:
        password = path.read_text(encoding="utf-8").strip()
    except (FileNotFoundError, OSError):
        return False
    if not password:
        return False
    db.set_settings(
        {"admin_password_hash": hash_password(password), "setup_completed": "1"}
    )
    logger.warning(
        "Migrated the legacy admin password from %s into the database; %s can now be deleted.",
        path,
        path,
    )
    return True


def _setup_token_path(data_dir: Path) -> Path:
    return data_dir / "setup_token"


def _issue_setup_token(data_dir: Path) -> str:
    token = secrets.token_urlsafe(24)
    _write_private(_setup_token_path(data_dir), token + "\n")
    return token


def _clear_setup_token(data_dir: Path) -> None:
    try:
        _setup_token_path(data_dir).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        logger.warning("could not remove the setup token file", exc_info=True)


def _setup_url(config: Config, token: str) -> str:
    base = config.public_url or config.https_url
    if not base:
        host = config.host
        if host in {"0.0.0.0", "::", ""}:
            host = socket.gethostname()
        base = f"http://{host}:{config.port}"
    return f"{base.rstrip('/')}/setup?token={token}"


def _expected_model_bytes(config: Config) -> int:
    # Only count the models this configuration actually loads.
    names: set[str] = set()
    if config.english_engine == "parakeet":
        names.add(config.parakeet_model)
    if config.non_english or config.english_engine == "whisper":
        names.add(config.model)
    if config.non_english:
        names.add(config.translate_model_name)
    total = 0
    for name in names:
        info = catalog.model_info(name)
        if info is not None:
            total += info.download_mb * 1024 * 1024
    return total


def _sync_upload_limit(config: Config) -> None:
    # Keep multipart spools in RAM; the body limiter rejects anything above the cap.
    # Only ever raised: lowering it while an upload streams could roll that upload to disk.
    MultiPartParser.spool_max_size = max(
        MultiPartParser.spool_max_size, config.max_upload_bytes + 8 * 1024 * 1024, 16 * 1024 * 1024
    )


def _start_engine_swap(app: FastAPI, new_config: Config, fields: set[str]) -> bool:
    """Load a replacement engine in the background when model settings changed."""
    if not fields & ENGINE_RELOAD_FIELDS:
        return False
    manager: EngineManager = app.state.manager
    if manager.busy:
        raise ApiError(
            409,
            "A model is already loading. Wait for it to finish and save again.",
            code="swap_in_progress",
        )
    expected = _expected_model_bytes(new_config) or None
    started = manager.request_swap(
        lambda: app.state.engine_factory(new_config),
        model=new_config.model,
        expected_bytes=expected,
    )
    if not started:
        raise ApiError(409, "A model is already loading.", code="swap_in_progress")
    return True


# --------------------------------------------------------------------------- app


def create_app(
    config: Config | None = None,
    *,
    engine: EngineProtocol | None = None,
    engine_factory: Any | None = None,
) -> FastAPI:
    config = config or Config.from_env()
    data_dir = config.data_dir
    data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    cuda.preload_cuda_libraries()

    db = Database(data_dir / "whisper.db")
    db.initialize()
    web_device = _ensure_web_device(db)
    legacy_migrated = _migrate_legacy_password(db, data_dir, config)
    settings_store = SettingsStore(config, db)
    config = settings_store.effective_config()
    session_secret = _load_session_secret(data_dir)
    setup_required = not bool(config.admin_password) and not bool(
        db.get_setting("admin_password_hash")
    )
    setup_token: str | None = None
    if setup_required:
        setup_token = _issue_setup_token(data_dir)
        logger.warning("First-run setup is required. Open %s", _setup_url(config, setup_token))
        logger.warning(
            "The one-time setup token is also in %s (it is deleted when setup finishes).",
            _setup_token_path(data_dir),
        )
        logger.warning(
            "In Docker, read the token from the data volume (or `docker logs`) and open "
            "the published address instead of the container hostname."
        )
    elif not legacy_migrated:
        _clear_setup_token(data_dir)

    _sync_upload_limit(config)

    engine_factory = engine_factory or WhisperEngine
    engine = engine or engine_factory(config)
    try:
        if config.non_english:
            catalog.validate_models(config.model, config.translate_model)
        elif not config.model.strip():
            raise ValueError("Choose a main model.")
    except ValueError as exc:
        # Env-pinned models skip the UI's validation; make the misconfiguration loud.
        logger.error("model configuration problem: %s", exc)
    if config.non_english and config.uses_turbo_without_translator:
        logger.warning(
            "WHUB_MODEL=%s cannot translate. Set WHUB_TRANSLATE_MODEL "
            "(for example large-v3) or non-English audio will fail.",
            config.model,
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        idle_task: asyncio.Task[None] | None = None
        # Do not download any model before the wizard has chosen one.
        if config.preload and not app.state.setup_required:
            try:
                await asyncio.to_thread(app.state.engine.load)
            except Exception:
                app.state.manager.set_error("Model preload failed. See the server log.")
                logger.exception("model preload failed; will retry on the first request")
            else:
                app.state.manager.mark_ready()

        async def idle_loop() -> None:
            while True:
                current = app.state.config
                timeout = current.model_idle_unload_seconds
                await asyncio.sleep(min(max(timeout / 4, 1.0), 30.0) if timeout > 0 else 5.0)
                if timeout <= 0:
                    continue
                try:
                    active = app.state.engine
                    unload_if_idle = getattr(active, "unload_if_idle", None)
                    if callable(unload_if_idle):
                        # The engine decides and unloads under its in-flight lock, so a
                        # request that starts at the same moment cannot be caught mid-decode.
                        await asyncio.to_thread(unload_if_idle, timeout)
                    else:
                        idle_for = getattr(active, "idle_seconds", 0.0)
                        busy = bool(getattr(active, "busy", False))
                        if idle_for >= timeout and active.models_loaded and not busy:
                            await asyncio.to_thread(active.unload)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("idle unload failed")

        idle_task = asyncio.create_task(idle_loop())
        app.state.jobs.start()
        logger.info(
            "whisper-hub %s ready: model=%s translate_model=%s english_engine=%s "
            "parakeet_model=%s non_english=%s device=%s data=%s",
            __version__,
            config.model,
            config.translate_model_name,
            config.english_engine,
            config.parakeet_model if config.english_engine == "parakeet" else None,
            config.non_english,
            getattr(app.state.engine, "device", config.device),
            data_dir,
        )
        try:
            yield
        finally:
            await app.state.jobs.stop()
            if idle_task is not None:
                idle_task.cancel()
                try:
                    await idle_task
                except (asyncio.CancelledError, Exception):
                    pass

    app = FastAPI(
        title="Whisper Hub",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.db = db
    app.state.engine = engine
    app.state.engine_factory = engine_factory
    app.state.manager = EngineManager(
        engine, on_swap=lambda new_engine: setattr(app.state, "engine", new_engine)
    )
    app.state.settings = settings_store
    app.state.session_secret = session_secret
    app.state.setup_required = setup_required
    app.state.setup_token = setup_token
    app.state.legacy_migrated = legacy_migrated
    app.state.limiter = InferenceLimiter(config.max_concurrency)
    app.state.cleaner = TextCleaner(config)
    app.state.stats_cache = {"at": 0.0, "value": None}
    app.state.device_seen = {}
    app.state.login_limiter = LoginLimiter()
    app.state.login_lock = asyncio.Lock()
    app.state.web_device_id = web_device["id"]
    app.state.forwarder = Forwarder(db)
    app.state.jobs = JobManager(app)

    app.add_middleware(
        RotatingSessionMiddleware,
        get_secret=lambda: app.state.session_secret,
        session_cookie="whub_session",
        max_age=30 * 24 * 3600,
        same_site="lax",
        https_only=False,
    )
    app.add_middleware(
        BodyLimitMiddleware,
        get_limits=lambda: (app.state.config.max_upload_bytes, app.state.config.max_upload_mb),
    )
    # The dashboard ships ~155 KB of uncompressed CSS/JS and re-fetches API
    # payloads every 10 s; gzip cuts both by roughly 4x. Small JSON stays identity
    # encoded.
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        # SameSite=Lax treats every port on a host as the same site, so on a homelab another
        # service could forge admin requests. Refuse unsafe cross-origin browser requests.
        if request.method not in ("GET", "HEAD", "OPTIONS") and not request.url.path.startswith("/v1/"):
            origin = request.headers.get("origin")
            if origin == "null":
                # Opaque origins (sandboxed iframes, data: URLs) are never the dashboard.
                return JSONResponse(
                    ApiError(403, "Cross-origin request refused.", code="cross_origin").body(),
                    status_code=403,
                )
            if origin:
                if urlparse(origin).netloc.lower() != (request.headers.get("host") or "").lower():
                    return JSONResponse(
                        ApiError(403, "Cross-origin request refused.", code="cross_origin").body(),
                        status_code=403,
                    )
            elif request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    ApiError(403, "Cross-origin request refused.", code="cross_origin").body(),
                    status_code=403,
                )
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        path = request.url.path
        if path.startswith("/static/"):
            version = ASSET_VERSIONS.get(path)
            if version is not None and request.query_params.get("v") == version:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                response.headers["Cache-Control"] = "no-cache"
        elif path.startswith(("/api/", "/v1/", "/healthz")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(exc.body(), status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(PayloadTooLarge)
    async def payload_handler(request: Request, exc: PayloadTooLarge) -> JSONResponse:
        return JSONResponse(
            {
                "error": {
                    "message": (
                        f"Upload exceeds the {request.app.state.config.max_upload_mb} MB limit."
                        if request.url.path.startswith(UPLOAD_PATHS)
                        else "Request body too large."
                    ),
                    "type": "invalid_request_error",
                    "code": "payload_too_large",
                }
            },
            status_code=413,
        )

    @app.exception_handler(OverflowError)
    async def overflow_handler(request: Request, exc: OverflowError) -> JSONResponse:
        # Ids/cursors beyond SQLite's 64-bit range cannot exist; treat them as bad input.
        return JSONResponse(ApiError(400, "Number out of range.", code="invalid_parameter").body(), status_code=400)

    # ------------------------------------------------------------ public endpoints

    @app.get("/readyz")
    async def readyz(request: Request) -> JSONResponse:
        """Readiness for Docker and proxies: 503 until a model is loaded and setup is done.

        ``/healthz`` stays a liveness probe that always answers 200; this one reports
        whether the hub can actually transcribe, so an unfinished wizard or a failed
        model load shows up as unhealthy instead of silently passing.
        """
        active = request.app.state.engine
        setup_required = bool(request.app.state.setup_required)
        loaded = bool(active.models_loaded)
        ready = loaded and not setup_required
        return JSONResponse(
            {
                "ready": ready,
                "setup_required": setup_required,
                "models_loaded": loaded,
                "state": request.app.state.manager.status()["state"],
            },
            status_code=200 if ready else 503,
        )

    @app.get("/healthz")
    async def healthz(request: Request) -> dict[str, Any]:
        current = request.app.state.config
        active = request.app.state.engine
        loaded = bool(active.models_loaded)
        return {
            "ok": True,
            "model": current.model,
            "translate_model": current.translate_model_name,
            "english_engine": current.english_engine,
            "parakeet_model": (
                current.parakeet_model if current.english_engine == "parakeet" else None
            ),
            "non_english": current.non_english,
            "device": getattr(active, "device", current.device),
            "models_loaded": loaded,
            "ready": loaded,
            "whisper_loaded": bool(getattr(active, "whisper_loaded", False)),
            "parakeet_loaded": bool(getattr(active, "parakeet_loaded", False)),
            "loaded_models": list(getattr(active, "loaded_models", []) or []),
            "model_status": request.app.state.manager.status()["state"],
        }

    @app.get("/v1/models")
    async def list_models(
        request: Request, device: dict[str, Any] = Depends(require_device)
    ) -> dict[str, Any]:
        current = request.app.state.config
        names = ["whisper-1", current.model]
        if current.translate_model_name != current.model:
            names.append(current.translate_model_name)
        if current.english_engine == "parakeet":
            names.append(current.parakeet_model)
        seen: set[str] = set()
        data = []
        for name in names:
            if name in seen:
                continue
            seen.add(name)
            data.append(
                {"id": name, "object": "model", "created": int(time.time()), "owned_by": "whisper-hub"}
            )
        return {"object": "list", "data": data}

    @app.get("/api/device/me")
    async def device_me(device: dict[str, Any] = Depends(require_device)) -> dict[str, Any]:
        return {"id": device["id"], "name": device["display_name"], "kind": device["kind"]}

    async def audio_endpoint(request: Request, device: dict[str, Any], endpoint: str) -> Response:
        async with _admission(request):
            return await _audio_endpoint(request, device, endpoint)

    async def _audio_endpoint(request: Request, device: dict[str, Any], endpoint: str) -> Response:
        data, fields = await _read_audio_form(request)
        options = parse_request_options(fields, request.query_params)
        requested = fields.get("response_format") or request.query_params.get("response_format")
        if not requested:
            # Apple Shortcuts shows the raw body in notifications/clipboard, so plain text is
            # what a Shortcut wants unless it explicitly asks for something else.
            agent = request.headers.get("user-agent", "")
            requested = "text" if agent.startswith(("BackgroundShortcutRunner", "Shortcuts")) else "json"
        response_format = requested.strip().lower()
        if response_format not in RESPONSE_FORMATS:
            raise ApiError(
                400,
                f"Unsupported response_format '{response_format}'. "
                f"Use one of: {', '.join(sorted(RESPONSE_FORMATS))}.",
                code="invalid_response_format",
            )
        if (fields.get("stream") or "").strip().lower() in {"1", "true", "yes", "on"}:
            return _stream_response(request, device, endpoint, data, fields, options)
        result, processing_ms = await _transcribe(
            request,
            data,
            prompt=fields.get("prompt"),
            language=_normalize_language(fields.get("language")),
            # Only plain text/JSON responses can drop timestamp tokens; subtitles and
            # verbose_json need segment times.
            without_timestamps=response_format in {"text", "json"},
            vocabulary=_device_vocabulary(request, device),
        )
        row, cleanup, original = await finish_transcript(
            request.app,
            device["id"],
            result,
            processing_ms,
            endpoint,
            request.headers.get("user-agent"),
            options,
        )
        return _audio_response(result, response_format, row, endpoint, cleanup, original)

    def _stream_response(
        request: Request,
        device: dict[str, Any],
        endpoint: str,
        data: bytes,
        fields: dict[str, str],
        options: RequestOptions | None = None,
    ) -> StreamingResponse:
        """OpenAI-style ``stream=true``: segment text as server-sent events while decoding.

        Emits ``transcript.text.delta`` events as Whisper finishes each segment and one
        ``transcript.text.done`` event with the final (cleaned, when cleanup is on) text.
        """
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[str] = asyncio.Queue()
        stopped = threading.Event()

        def on_segment(segment: dict[str, Any]) -> None:
            if stopped.is_set():
                raise TranscriptionCancelled()
            text = request.app.state.dictionary.apply(str(segment.get("text") or ""))
            if text:
                loop.call_soon_threadsafe(queue.put_nowait, text)

        task = asyncio.ensure_future(
            _transcribe(
                request,
                data,
                prompt=fields.get("prompt"),
                language=_normalize_language(fields.get("language")),
                without_timestamps=True,
                vocabulary=_device_vocabulary(request, device),
                on_segment=on_segment,
            )
        )
        task.add_done_callback(lambda t: t.cancelled() or t.exception())

        def sse(payload: dict[str, Any]) -> str:
            return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"

        async def events():
            first = True
            try:
                while True:
                    getter = asyncio.ensure_future(queue.get())
                    done, _ = await asyncio.wait({getter, task}, return_when=asyncio.FIRST_COMPLETED)
                    if getter not in done:
                        getter.cancel()
                        break
                    text = getter.result()
                    yield sse({"type": "transcript.text.delta", "delta": text.lstrip() if first else text})
                    first = False
                while not queue.empty():
                    text = queue.get_nowait()
                    yield sse({"type": "transcript.text.delta", "delta": text.lstrip() if first else text})
                    first = False
                try:
                    result, processing_ms = task.result()
                except ApiError as exc:
                    yield sse({"type": "error", **exc.body()})
                    return
                row, cleanup, original = await finish_transcript(
                    request.app, device["id"], result, processing_ms, endpoint,
                    request.headers.get("user-agent"), options,
                )
                done_event: dict[str, Any] = {"type": "transcript.text.done", "text": result.text}
                if row is not None:
                    done_event["whub_transcription_id"] = row["id"]
                if cleanup.status != CLEANUP_OFF:
                    done_event["whub_cleanup"] = cleanup.status
                    done_event["whub_raw_text"] = original
                done_event["whub_detected_language"] = result.detected_language
                if cleanup.warning:
                    done_event["whub_warnings"] = [WARNING_MESSAGES.get(cleanup.warning, cleanup.warning)]
                yield sse(done_event)
            finally:
                stopped.set()

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.post("/v1/audio/transcriptions")
    async def transcriptions(request: Request, device: dict[str, Any] = Depends(require_device)) -> Response:
        return await audio_endpoint(request, device, "transcriptions")

    @app.post("/v1/audio/translations")
    async def translations(request: Request, device: dict[str, Any] = Depends(require_device)) -> Response:
        return await audio_endpoint(request, device, "translations")

    # ------------------------------------------------------------- pairing (public)

    @app.get("/pair/{code}", response_class=HTMLResponse)
    async def pair_page(request: Request, code: str) -> HTMLResponse:
        pairing = request.app.state.db.get_pairing(hash_device_key(code))
        headers = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"}
        if pairing is None:
            return HTMLResponse(
                render_error_page(
                    "This pairing link is not valid",
                    "Check that the whole link was copied, or create a new pairing code in the dashboard.",
                ),
                status_code=404,
                headers=headers,
            )
        if pairing["claimed"]:
            return HTMLResponse(
                render_error_page(
                    "This pairing link was already used",
                    "API keys are shown only once. Create a fresh pairing code from the dashboard "
                    "if you need to link this device again.",
                ),
                status_code=410,
                headers=headers,
            )
        if pairing["expired"] or pairing["device_deleted_at"]:
            return HTMLResponse(
                render_error_page(
                    "This pairing link has expired",
                    "Pairing codes last 15 minutes. Create a new one from the dashboard.",
                ),
                status_code=410,
                headers=headers,
            )
        return HTMLResponse(
            render_pair_page(
                pairing["display_name"],
                pairing["device_kind"],
                _base_url(request),
                code,
                _human_expiry(pairing["expires_at"]),
            ),
            headers=headers,
        )

    @app.post("/pair/{code}")
    async def claim_pairing(request: Request, code: str) -> Response:
        db_ = request.app.state.db
        key = generate_device_key()
        device = db_.claim_pairing(hash_device_key(code), hash_device_key(key), display_prefix(key))
        headers = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"}
        if device is None:
            existing = db_.get_pairing(hash_device_key(code))
            message = (
                "This pairing link was already used or has expired."
                if existing is not None
                else "This pairing link is not valid."
            )
            if _wants_json(request):
                raise ApiError(410 if existing is not None else 404, message, code="pairing_unavailable")
            return HTMLResponse(
                render_error_page(
                    "This pairing link is no longer usable",
                    message + " Create a new pairing code from the dashboard.",
                ),
                status_code=410 if existing is not None else 404,
                headers=headers,
            )
        base_url = _base_url(request)
        payload = setup_payload(
            base_url,
            key,
            device["display_name"],
            device["kind"],
            request.app.state.config.model,
            request.app.state.config.https_url,
        )
        if _wants_json(request):
            return JSONResponse(
                {"device": _device_payload(device), "api_key": key, "base_url": base_url, "setup": payload},
                headers=headers,
            )
        return HTMLResponse(render_setup_page(payload), headers=headers)

    # ---------------------------------------------------------------- first-run setup

    def require_setup_token(request: Request, token: Any) -> None:
        if not request.app.state.setup_required:
            raise ApiError(410, "Setup is already complete.", code="setup_complete")
        expected = request.app.state.setup_token
        if not isinstance(token, str) or not expected or not constant_time_equals(token, expected):
            raise ApiError(
                403,
                "Invalid or missing setup token. Open the setup URL printed in the server log.",
                type_="authentication_error",
                code="invalid_setup_token",
            )

    @app.get("/api/setup/status")
    async def setup_status(request: Request, token: str | None = None) -> dict[str, Any]:
        required = bool(request.app.state.setup_required)
        expected = request.app.state.setup_token
        token_valid = bool(
            required and token and expected and constant_time_equals(token, expected)
        )
        return {
            "setup_required": required,
            "token_valid": token_valid,
            "authenticated": (getattr(request, "session", None) or {}).get("admin") is True,
        }

    @app.post("/api/setup/password")
    async def setup_password(request: Request) -> dict[str, Any]:
        payload = await _json_body(request)
        require_setup_token(request, payload.get("token"))
        try:
            password = validate_new_password(payload.get("password"), payload.get("confirm"))
        except ValueError as exc:
            raise ApiError(400, str(exc), code="invalid_password") from None
        request.app.state.db.set_setting("admin_password_hash", hash_password(password))
        logger.info("admin password set during first-run setup")
        return {"ok": True}

    @app.get("/api/setup/hardware")
    async def setup_hardware(request: Request, token: str | None = None) -> dict[str, Any]:
        require_setup_token(request, token)
        detected = hardware.detect_hardware()
        store: SettingsStore = request.app.state.settings
        return {
            "hardware": detected,
            "catalog": catalog.catalog_payload(),
            # Fields pinned by WHUB_* env vars: the wizard shows them read-only.
            "locked": dict(store.locked),
            "values": {field: store.snapshot().get(field) for field in store.locked},
        }

    @app.post("/api/setup/finish")
    async def setup_finish(request: Request) -> dict[str, Any]:
        payload = await _json_body(request)
        require_setup_token(request, payload.get("token"))
        db_ = request.app.state.db
        if not db_.get_setting("admin_password_hash") and not request.app.state.config.admin_password:
            raise ApiError(400, "Set a password before finishing setup.", code="password_required")
        english_engine = str(payload.get("english_engine") or "whisper").strip().lower()
        if english_engine == "parakeet" and not hardware.moondream_available():
            raise ApiError(
                400,
                "The Parakeet engine is not installed. Run 'uv sync --extra parakeet' first.",
                code="parakeet_unavailable",
            )
        selection = {
            "model": payload.get("model"),
            "translate_model": payload.get("translate_model") or "",
            "english_engine": english_engine,
            "non_english": payload.get("non_english", False),
            "public_url": payload.get("public_url") or "",
            "https_url": payload.get("https_url") or "",
        }
        # Env vars win over the wizard (env > DB > default), so pinned fields are skipped
        # rather than making setup impossible to finish.
        for field in request.app.state.settings.locked:
            selection.pop(field, None)
        try:
            new_config = request.app.state.settings.update(selection)
        except EnvLockedError as exc:
            raise ApiError(409, str(exc), code="env_locked") from None
        except SettingsError as exc:
            raise ApiError(400, str(exc), code="invalid_setting") from None
        db_.set_settings({"setup_completed": "1"})
        request.app.state.setup_required = False
        request.app.state.setup_token = None
        _clear_setup_token(data_dir)
        request.app.state.config = new_config
        _sync_upload_limit(new_config)
        reload_started = False
        try:
            reload_started = _start_engine_swap(app, new_config, set(selection))
        except ApiError:
            logger.exception("could not start the model load after setup")
        request.session.clear()
        request.session["admin"] = True
        logger.info("first-run setup complete")
        return {
            "authenticated": True,
            "reload_started": reload_started,
            "model_status": request.app.state.manager.status(),
        }

    # ---------------------------------------------------------------- admin: auth

    @app.post("/api/login")
    async def login(request: Request) -> JSONResponse:
        if request.app.state.setup_required:
            raise ApiError(
                409,
                "This instance is in first-run setup. Open the setup URL printed in the server log.",
                type_="authentication_error",
                code="setup_required",
            )
        limiter: LoginLimiter = request.app.state.login_limiter
        ip = _client_ip(request)
        limiter.check(ip)
        payload = await _json_body(request)
        password = payload.get("password")
        if not isinstance(password, str):
            raise ApiError(400, "Password is required.", code="invalid_password")
        # One attempt at a time: parallel guesses would otherwise all pass the limiter
        # before the first failure is recorded. scrypt runs off the event loop.
        async with request.app.state.login_lock:
            limiter.check(ip)
            valid = await asyncio.to_thread(_password_matches, request.app, password)
            if not valid:
                limiter.record_failure(ip)
                raise ApiError(401, "Incorrect password.", type_="authentication_error", code="invalid_password")
        limiter.record_success(ip)
        request.session.clear()
        request.session["admin"] = True
        return JSONResponse({"authenticated": True})

    @app.post("/api/logout")
    async def logout(request: Request) -> JSONResponse:
        request.session.clear()
        return JSONResponse({"ok": True})

    @app.get("/api/session")
    async def session_info(request: Request) -> JSONResponse:
        authenticated = (getattr(request, "session", None) or {}).get("admin") is True
        return JSONResponse({"authenticated": authenticated})

    # ---------------------------------------------------------------- admin: API

    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

    @admin.get("/devices")
    async def admin_devices(request: Request) -> dict[str, Any]:
        return {"devices": [_device_payload(d) for d in request.app.state.db.list_devices()]}

    @admin.post("/devices")
    async def admin_create_device(request: Request) -> dict[str, Any]:
        payload = await _json_body(request)
        name = _clean_name(payload.get("name"))
        kind = _clean_kind(payload.get("kind"), default="other")
        db_ = request.app.state.db
        device = db_.create_device(name, kind)
        pairing = _new_pairing(request, device["id"])
        return {"device": _device_payload(device), "pairing": pairing}

    @admin.patch("/devices/{device_id}")
    async def admin_update_device(request: Request, device_id: int) -> dict[str, Any]:
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None:
            raise ApiError(404, "Device not found.", code="not_found")
        if device["builtin"]:
            raise ApiError(400, "The built-in web dashboard device cannot be modified.", code="builtin_device")
        payload = await _json_body(request)
        name = _clean_name(payload["name"]) if "name" in payload else None
        kind = _clean_kind(payload["kind"]) if "kind" in payload else None
        vocabulary = _clean_vocabulary(payload["vocabulary"]) if "vocabulary" in payload else None
        updated = db_.rename_device(device_id, name=name, kind=kind, vocabulary=vocabulary)
        assert updated is not None
        return {"device": _device_payload(updated)}

    @admin.post("/devices/{device_id}/revoke")
    async def admin_revoke_device(request: Request, device_id: int) -> dict[str, Any]:
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None:
            raise ApiError(404, "Device not found.", code="not_found")
        if device["builtin"]:
            raise ApiError(400, "The built-in web dashboard device cannot be revoked.", code="builtin_device")
        db_.revoke_device(device_id)
        updated = db_.get_device(device_id)
        assert updated is not None
        return {"device": _device_payload(updated)}

    @admin.delete("/devices/{device_id}")
    async def admin_delete_device(request: Request, device_id: int) -> dict[str, Any]:
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None:
            raise ApiError(404, "Device not found.", code="not_found")
        if device["builtin"]:
            raise ApiError(400, "The built-in web dashboard device cannot be deleted.", code="builtin_device")
        delete_history = request.query_params.get("delete_history", "false").lower() in {"1", "true", "yes"}
        db_.delete_device(device_id, delete_history=delete_history)
        return {"ok": True, "delete_history": delete_history}

    @admin.get("/devices/{device_id}/pairing")
    async def admin_device_pairing(request: Request, device_id: int) -> dict[str, Any]:
        """Whether the device's latest pairing code is still open, claimed or expired.

        Lets the pairing dialog tell "waiting for the device" from "linked" without
        guessing from the device status.
        """
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None or device["deleted"]:
            raise ApiError(404, "Device not found.", code="not_found")
        return {"pairing": db_.latest_pairing(device_id)}

    @admin.post("/devices/{device_id}/rotate")
    async def admin_rotate_device_key(request: Request, device_id: int) -> dict[str, Any]:
        """Issue a fresh key in one step; the old key stops working immediately.

        The new key is returned once and never stored in clear text, so the dashboard
        has to show it right away.
        """
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None or device["deleted"]:
            raise ApiError(404, "Device not found.", code="not_found")
        if device["builtin"]:
            raise ApiError(400, "The built-in web dashboard device has no key.", code="builtin_device")
        key = generate_device_key()
        db_.set_device_key(device_id, hash_device_key(key), display_prefix(key))
        # An outstanding pairing link must not be able to replace the key just rotated in.
        db_.delete_pairing_codes(device_id)
        updated = db_.get_device(device_id)
        assert updated is not None
        return {"device": _device_payload(updated), "api_key": key}

    @admin.post("/devices/{device_id}/pair")
    async def admin_pair_device(request: Request, device_id: int) -> dict[str, Any]:
        db_ = request.app.state.db
        device = db_.get_device(device_id)
        if device is None or device["deleted"]:
            raise ApiError(404, "Device not found.", code="not_found")
        if device["builtin"]:
            raise ApiError(400, "The built-in web dashboard device cannot be paired.", code="builtin_device")
        return {"device": _device_payload(device), "pairing": _new_pairing(request, device_id)}

    @admin.get("/transcriptions")
    async def admin_transcriptions(request: Request) -> dict[str, Any]:
        params = request.query_params
        device_id: int | None = None
        if params.get("device_id"):
            try:
                device_id = int(params["device_id"])
            except ValueError:
                raise ApiError(400, "device_id must be an integer.", code="invalid_device_id") from None
        try:
            before = decode_cursor(params.get("before"))
        except ValueError:
            raise ApiError(400, "Invalid pagination cursor.", code="invalid_cursor") from None
        try:
            limit = int(params.get("limit", "50"))
        except ValueError:
            raise ApiError(400, "limit must be an integer.", code="invalid_limit") from None
        limit = max(1, min(limit, 200))
        items, has_more = request.app.state.db.list_transcriptions(
            device_id=device_id,
            q=params.get("q"),
            before=before,
            limit=limit,
            starred=_flag(params.get("starred")),
            tag=(params.get("tag") or "").strip() or None,
        )
        next_cursor = None
        if has_more and items:
            next_cursor = encode_cursor(items[-1]["created_at"], items[-1]["id"])
        return {"items": items, "next_cursor": next_cursor, "has_more": has_more}

    # Before /transcriptions/{row_id}, which would claim the path.
    @admin.get("/transcriptions/ids")
    async def admin_transcription_ids(request: Request) -> dict[str, Any]:
        """Every id the history filters match, so "Select all" reaches beyond the loaded page."""
        ids = await asyncio.to_thread(request.app.state.db.matching_ids, **_history_filters(request))
        return {"ids": ids}

    @admin.post("/transcriptions/bulk")
    async def admin_bulk_transcriptions(request: Request) -> Any:
        """Delete, star or export a selection. Ids that no longer exist are skipped."""
        payload = await _json_body(request)
        ids = payload.get("ids")
        if not isinstance(ids, list) or not ids or any(type(item) is not int for item in ids):
            raise ApiError(400, "Select at least one transcript.", code="invalid_ids")
        db_ = request.app.state.db
        action = payload.get("action")
        if action == "export":
            return StreamingResponse(
                notes.markdown_chunks(db_.transcriptions_by_id(ids), "Whisper Hub notes"),
                media_type="text/markdown; charset=utf-8",
            )
        if action == "delete":
            count = await asyncio.to_thread(db_.delete_transcriptions, ids)
        elif action == "star":
            count = await asyncio.to_thread(db_.star_transcriptions, ids)
        else:
            raise ApiError(400, "action must be delete, star or export.", code="invalid_action")
        request.app.state.stats_cache["value"] = None
        return {"ok": True, "count": count}

    @admin.get("/transcriptions/{row_id}")
    async def admin_transcription(request: Request, row_id: int) -> dict[str, Any]:
        item = request.app.state.db.get_transcription(row_id)
        if item is None:
            raise ApiError(404, "Transcription not found.", code="not_found")
        return item

    @admin.delete("/transcriptions/{row_id}")
    async def admin_delete_transcription(request: Request, row_id: int) -> dict[str, Any]:
        if not request.app.state.db.delete_transcription(row_id):
            raise ApiError(404, "Transcription not found.", code="not_found")
        return {"ok": True}

    @admin.get("/stats")
    async def admin_stats(request: Request) -> dict[str, Any]:
        db_ = request.app.state.db
        stats, devices = await _cached_stats(request)
        per_device = [
            {
                "id": device["id"],
                "name": device["display_name"],
                "kind": device["kind"],
                "status": device["status"],
                "transcriptions": device["transcription_count"],
                "audio_seconds": round(float(device.get("audio_seconds") or 0), 1),
                "last_transcription_at": device["last_transcription_at"],
            }
            for device in devices
        ]
        current = request.app.state.config
        active = request.app.state.engine
        model_status = request.app.state.manager.status()
        model_status["model"] = current.model
        model_status["translate_model"] = current.translate_model_name

        def time_saved(period: str) -> float:
            # Typing the same words at the user's speed, minus the time spent talking.
            typing = stats[f"spoken_words_{period}"] / current.typing_wpm * 60
            return round(max(0.0, typing - stats[f"audio_seconds_{period}"]), 1)

        return {
            **stats,
            "typing_wpm": current.typing_wpm,
            "time_saved_seconds_total": time_saved("total"),
            "time_saved_seconds_today": time_saved("today"),
            "per_device": per_device,
            "model": current.model,
            "translate_model": current.translate_model_name,
            "english_engine": current.english_engine,
            "parakeet_model": (
                current.parakeet_model if current.english_engine == "parakeet" else None
            ),
            "non_english": current.non_english,
            "device": getattr(active, "device", current.device),
            "compute_type": getattr(active, "compute_type", None),
            "models_loaded": bool(active.models_loaded),
            "whisper_loaded": bool(getattr(active, "whisper_loaded", False)),
            "parakeet_loaded": bool(getattr(active, "parakeet_loaded", False)),
            "loaded_models": list(getattr(active, "loaded_models", []) or []),
            "model_status": model_status,
            "version": __version__,
        }

    @admin.post("/cleanup/test")
    async def admin_cleanup_test(request: Request) -> dict[str, Any]:
        """Run one sample through the cleanup endpoint (the settings page test button).

        Unsaved form values are accepted so a configuration can be tried before saving,
        and the test runs even while cleanup is switched off.
        """
        payload = await _json_body(request)
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ApiError(400, "Provide some text to clean up.", code="invalid_text")
        if len(text) > 5000:
            raise ApiError(400, "Test text must be 5000 characters or fewer.", code="invalid_text")
        store: SettingsStore = request.app.state.settings
        try:
            overrides = store.cleanup_overrides(payload)
            test_config = replace(request.app.state.config, cleanup_enabled=True, **overrides)
        except SettingsError as exc:
            raise ApiError(400, str(exc), code="invalid_setting") from None
        cleaner = TextCleaner(test_config)
        outcome = await cleaner.clean(text)
        return {"text": outcome.text, **outcome.as_dict(), "endpoint": cleaner.endpoint}

    @admin.post("/web-transcribe")
    async def admin_web_transcribe(request: Request) -> dict[str, Any]:
        async with _admission(request):
            return await _web_transcribe(request)

    async def _web_transcribe(request: Request) -> dict[str, Any]:
        data, fields = await _read_audio_form(request)
        result, processing_ms = await _transcribe(
            request,
            data,
            prompt=fields.get("prompt"),
            language=_normalize_language(fields.get("language")),
            vocabulary=request.app.state.dictionary.hints(request.app.state.config.default_vocabulary),
        )
        row, cleanup, raw_text = await finish_transcript(
            request.app,
            request.app.state.web_device_id,
            result,
            processing_ms,
            "web",
            request.headers.get("user-agent"),
        )
        return {
            "transcription": row,
            "text": result.text,
            "raw_text": raw_text,
            "cleanup": cleanup.as_dict(),
            "detected_language": result.detected_language,
            "language_probability": result.language_probability,
            "task": result.task,
            "duration": result.duration_s,
            "processing_ms": processing_ms,
            "model": result.model or request.app.state.config.model,
        }

    def _settings_payload(request: Request) -> dict[str, Any]:
        store: SettingsStore = request.app.state.settings
        current = request.app.state.config
        payload = store.payload()
        payload["model_status"] = request.app.state.manager.status()
        payload["parakeet_available"] = hardware.moondream_available()
        payload["server"] = {
            "host": current.host,
            "port": current.port,
            "data_dir": str(current.data_dir),
            "version": __version__,
            "preload": current.preload,
        }
        return payload

    @admin.get("/settings")
    async def admin_get_settings(request: Request) -> dict[str, Any]:
        return _settings_payload(request)

    @admin.post("/settings")
    async def admin_update_settings(request: Request) -> dict[str, Any]:
        store: SettingsStore = request.app.state.settings
        manager: EngineManager = request.app.state.manager
        payload = await _json_body(request)
        snapshot = store.snapshot()
        # Only fields whose value actually changes count: the dashboard posts every field.
        changing = {
            field for field in set(payload) & ENGINE_RELOAD_FIELDS
            if str(payload[field]).strip().lower() != str(snapshot.get(field)).strip().lower()
        }
        if manager.busy and changing:
            raise ApiError(
                409,
                "A model is already loading. Wait for it to finish and save again.",
                code="swap_in_progress",
            )
        old = request.app.state.config
        old_engine = store.snapshot().get("english_engine")
        if (
            payload.get("english_engine") == "parakeet"
            and old_engine != "parakeet"
            and not hardware.moondream_available()
        ):
            raise ApiError(
                400,
                "The Parakeet engine is not installed. Run 'uv sync --extra parakeet' first.",
                code="parakeet_unavailable",
            )
        try:
            new_config = store.update(payload)
        except EnvLockedError as exc:
            raise ApiError(409, str(exc), code="env_locked") from None
        except SettingsError as exc:
            raise ApiError(400, str(exc), code="invalid_setting") from None
        request.app.state.config = new_config
        _sync_upload_limit(new_config)
        # Per-request settings the running engine reads from its own config.
        active = request.app.state.engine
        if isinstance(getattr(active, "config", None), Config):
            active.config = replace(
                active.config,
                beam_size=new_config.beam_size,
                translate_beam_size=new_config.translate_beam_size,
                lang_confidence=new_config.lang_confidence,
                honor_client_language=new_config.honor_client_language,
                max_audio_seconds=new_config.max_audio_seconds,
            )
        if new_config.max_concurrency != old.max_concurrency:
            await request.app.state.limiter.resize(new_config.max_concurrency)
        engine_changed = request.app.state.manager.status()["state"] == "error" and bool(
            set(payload) & ENGINE_RELOAD_FIELDS
        )
        engine_changed = engine_changed or (
            new_config.model,
            new_config.translate_model_name,
            new_config.english_engine,
            new_config.device,
            new_config.compute_type,
            new_config.cpu_threads,
            new_config.parakeet_model,
            new_config.non_english,
        ) != (
            old.model,
            old.translate_model_name,
            old.english_engine,
            old.device,
            old.compute_type,
            old.cpu_threads,
            old.parakeet_model,
            old.non_english,
        )
        reload_requested = False
        if engine_changed:
            reload_requested = _start_engine_swap(
                request.app, new_config, set(ENGINE_RELOAD_FIELDS)
            )
        # Same shape as GET so the dashboard can re-render from the response directly.
        return {"ok": True, "reload_requested": reload_requested, **_settings_payload(request)}

    @admin.post("/password")
    async def admin_change_password(request: Request) -> dict[str, Any]:
        current = request.app.state.config
        if current.admin_password:
            raise ApiError(
                409,
                "The password is set by WHUB_ADMIN_PASSWORD and cannot be changed here.",
                code="env_locked",
            )
        payload = await _json_body(request)
        limiter: LoginLimiter = request.app.state.login_limiter
        key = "password-change:" + _client_ip(request)
        async with request.app.state.login_lock:
            limiter.check(key)
            current_ok = await asyncio.to_thread(
                _password_matches, request.app, str(payload.get("current_password") or "")
            )
            if not current_ok:
                limiter.record_failure(key)
                raise ApiError(401, "The current password is incorrect.", code="invalid_password")
        limiter.record_success(key)
        try:
            password = validate_new_password(payload.get("new_password"), payload.get("confirm"))
        except ValueError as exc:
            raise ApiError(400, str(exc), code="invalid_password") from None
        hashed = await asyncio.to_thread(hash_password, password)
        request.app.state.db.set_setting("admin_password_hash", hashed)
        # A new password signs out every other session; this one is re-issued below.
        request.app.state.session_secret = _rotate_session_secret(data_dir)
        request.session.clear()
        request.session["admin"] = True
        return {"ok": True}

    @admin.post("/logout-all")
    async def admin_logout_all(request: Request) -> dict[str, Any]:
        # Rotating the signing key invalidates every existing session cookie.
        request.app.state.session_secret = _rotate_session_secret(data_dir)
        request.session.clear()
        return {"ok": True}

    @admin.get("/export")
    async def admin_export(request: Request) -> Response:
        fmt = (request.query_params.get("format") or "json").strip().lower()
        if fmt not in ("json", "csv", "md"):
            raise ApiError(400, "Export format must be json, csv or md.", code="invalid_format")
        db_ = request.app.state.db
        filters = _history_filters(request)
        fields = ["created_at", "device", "detected_language", "task", "text", "title", "starred", "tags"]

        def pages() -> Iterator[list[dict[str, Any]]]:
            for page in db_.iter_transcriptions(**filters):
                yield [
                    {
                        "created_at": item["created_at"],
                        "device": item["device_name"] or "Deleted device",
                        "detected_language": item["detected_language"],
                        "task": item["task"],
                        "text": item["text"],
                        "title": item.get("title"),
                        "starred": bool(item.get("starred")),
                        "tags": ", ".join(item.get("tags") or []) if fmt == "csv" else item.get("tags") or [],
                    }
                    for item in page
                ]

        if fmt == "md":
            return StreamingResponse(
                notes.markdown_chunks(db_.iter_transcriptions(**filters), "Whisper Hub notes"),
                media_type="text/markdown; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="whisper-hub-notes.md"'},
            )

        def csv_chunks() -> Iterator[str]:
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=fields)
            buffer.write("\ufeff")
            writer.writeheader()
            for rows in pages():
                # Spreadsheets evaluate cells starting with = + - @ as formulas; any paired
                # device can put arbitrary text in the history, so neutralize them.
                writer.writerows(
                    {
                        key: ("'" + value if isinstance(value, str) and value[:1] in "=+-@\t\r" and value else value)
                        for key, value in row.items()
                    }
                    for row in rows
                )
                yield buffer.getvalue()
                buffer.seek(0)
                buffer.truncate()
            if buffer.getvalue():
                yield buffer.getvalue()

        def json_chunks() -> Iterator[str]:
            # Same bytes as json.dumps(all_rows, indent=2), built one page at a time.
            first = True
            for rows in pages():
                body = json.dumps(rows, ensure_ascii=False, indent=2)[2:-2]
                yield ("[\n" if first else ",\n") + body
                first = False
            yield "[]" if first else "\n]"

        # Streamed from a worker thread page by page: constant memory, and the event loop
        # keeps serving dictations while a large history exports.
        if fmt == "csv":
            return StreamingResponse(
                csv_chunks(),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="whisper-hub-history.csv"'},
            )
        return StreamingResponse(
            json_chunks(),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="whisper-hub-history.json"'},
        )

    @admin.delete("/history")
    async def admin_delete_history(request: Request) -> dict[str, Any]:
        if (request.query_params.get("confirm") or "") != "DELETE":
            raise ApiError(
                400,
                "Deleting all history requires confirm=DELETE.",
                code="confirmation_required",
            )
        deleted = request.app.state.db.clear_transcriptions()
        return {"ok": True, "deleted": deleted}

    @admin.get("/model-status")
    async def admin_model_status(request: Request) -> dict[str, Any]:
        status = request.app.state.manager.status()
        status["model"] = request.app.state.config.model
        status["translate_model"] = request.app.state.config.translate_model_name
        status["non_english"] = request.app.state.config.non_english
        status["loaded_models"] = list(
            getattr(request.app.state.engine, "loaded_models", []) or []
        )
        return status

    @admin.get("/setup")
    async def admin_setup(request: Request) -> dict[str, Any]:
        current = request.app.state.config
        return guides_for_setup(_base_url(request), current.model, current.https_url)

    app.include_router(admin)
    jobs_module.register(app)
    notes.register(app)
    dictionary.register(app)
    forwarding.register(app)
    live.register(app)

    # ---------------------------------------------------------------- dashboard SPA

    def _dashboard_html(request: Request) -> Response:
        # Same HTML every request (only the asset versions differ per release), so
        # keep the ETag and still answer conditional GETs with a 304.
        etag = request.headers.get("if-none-match") or ""
        if INDEX_ETAG in {value.strip() for value in etag.split(",")}:
            return Response(
                status_code=304, headers={"Cache-Control": "no-cache", "ETag": INDEX_ETAG}
            )
        return HTMLResponse(
            INDEX_HTML, headers={"Cache-Control": "no-cache", "ETag": INDEX_ETAG}
        )

    @app.get("/", include_in_schema=False)
    async def index(request: Request) -> Response:
        return _dashboard_html(request)

    @app.get("/setup", include_in_schema=False)
    async def setup_page(request: Request) -> Response:
        return _dashboard_html(request)

    @app.get("/favicon.svg", include_in_schema=False)
    async def favicon() -> FileResponse:
        return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")

    webapp.register(app, STATIC_DIR, ASSET_VERSIONS)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    return app


def run(config: Config | None = None) -> None:
    config = config or Config.from_env()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = create_app(config)
    uvicorn.run(
        app,
        host=config.host,
        port=config.port,
        log_level="info",
        access_log=False,
        # Client addresses come from X-Forwarded-For only for these peers; without this
        # every login behind a proxy on another host shares one rate-limit bucket.
        proxy_headers=True,
        forwarded_allow_ips=config.trusted_proxies,
    )
