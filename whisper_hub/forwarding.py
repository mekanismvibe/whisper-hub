"""Forward finished transcripts to webhooks, ntfy topics and markdown folders.

Destinations are configured in the dashboard. Each one applies to every device or to a
chosen set of devices, so one phone can feed an Obsidian inbox while a desktop posts to
an automation webhook. Delivery runs in the background with a few retries and never
delays or fails the transcription request itself.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, Request

from . import __version__
from .auth import require_admin
from .db import Database
from .errors import ApiError

logger = logging.getLogger(__name__)

KINDS = ("webhook", "ntfy", "markdown")
SECRET_MASK = "••••••"
SECRET_FIELDS = {"webhook": ("secret",), "ntfy": ("token",), "markdown": ()}
RETRY_DELAYS = (0.0, 5.0, 30.0)
TIMEOUT_SECONDS = 10.0
MAX_DESTINATIONS = 50
_TOPIC = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_UNSAFE_FILENAME = re.compile(r"[^\w\- .]+", re.UNICODE)


class DestinationError(ValueError):
    """A destination configuration was rejected."""


# --------------------------------------------------------------------------- config


def _url(value: Any, label: str) -> str:
    text = str(value or "").strip()
    try:
        parsed = urlparse(text)
        parsed.port  # raises on a malformed port
    except ValueError:
        raise DestinationError(f"{label} must be an http:// or https:// URL.") from None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise DestinationError(f"{label} must be an http:// or https:// URL.")
    if len(text) > 2000:
        raise DestinationError(f"{label} is too long.")
    return text


def _secret(value: Any, stored: str, label: str) -> str:
    text = str(value or "").strip()
    if text == SECRET_MASK:
        return stored
    if len(text) > 500 or "\n" in text or "\r" in text:
        raise DestinationError(f"{label} must be one line of at most 500 characters.")
    return text


def _clean_config(kind: str, raw: Any, stored: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise DestinationError("config must be an object.")
    if kind == "webhook":
        return {
            "url": _url(raw.get("url"), "Webhook URL"),
            "secret": _secret(raw.get("secret"), str(stored.get("secret") or ""), "Signing secret"),
        }
    if kind == "ntfy":
        server = str(raw.get("server") or "").strip().rstrip("/") or "https://ntfy.sh"
        topic = str(raw.get("topic") or "").strip()
        if not _TOPIC.match(topic):
            raise DestinationError("The ntfy topic must be 1-64 letters, digits, - or _.")
        try:
            priority = int(raw.get("priority") or 3)
        except (TypeError, ValueError):
            raise DestinationError("ntfy priority must be a number from 1 to 5.") from None
        if not 1 <= priority <= 5:
            raise DestinationError("ntfy priority must be a number from 1 to 5.")
        return {
            "server": _url(server, "ntfy server"),
            "topic": topic,
            "token": _secret(raw.get("token"), str(stored.get("token") or ""), "Access token"),
            "priority": priority,
        }
    if kind == "markdown":
        folder = str(raw.get("folder") or "").strip()
        if not folder or not os.path.isabs(folder):
            raise DestinationError("The markdown folder must be an absolute path on the server.")
        path = Path(folder)
        if not path.is_dir():
            raise DestinationError(f"{folder} does not exist or is not a folder on the server.")
        if not os.access(path, os.W_OK):
            raise DestinationError(f"The server cannot write to {folder}.")
        layout = str(raw.get("layout") or "daily").strip().lower()
        if layout not in {"daily", "note"}:
            raise DestinationError("Markdown layout must be daily or note.")
        return {"folder": str(path), "layout": layout, "per_device": bool(raw.get("per_device"))}
    raise DestinationError(f"Destination type must be one of: {', '.join(KINDS)}.")


def validate_destination(
    payload: dict[str, Any], existing: dict[str, Any] | None = None, *, device_ids: set[int]
) -> dict[str, Any]:
    """Normalize a create/update payload into DB columns."""
    current = public_fields(existing) if existing else {}
    stored_config = json.loads(existing["config_json"]) if existing else {}
    name = " ".join(str(payload.get("name", current.get("name", "")) or "").split())
    if not name:
        raise DestinationError("Give the destination a name.")
    if len(name) > 80:
        raise DestinationError("Destination names must be 80 characters or fewer.")
    kind = str(payload.get("kind", current.get("kind", "")) or "").strip().lower()
    if kind not in KINDS:
        raise DestinationError(f"Destination type must be one of: {', '.join(KINDS)}.")
    if existing and kind != existing["kind"]:
        stored_config = {}
    config = _clean_config(kind, payload.get("config", stored_config), stored_config)
    enabled = payload.get("enabled", current.get("enabled", True))
    raw_devices = payload.get("device_ids", current.get("device_ids"))
    if raw_devices is None:
        devices_json = None
    else:
        if not isinstance(raw_devices, list):
            raise DestinationError("device_ids must be a list of device ids, or null for all devices.")
        try:
            chosen = sorted({int(item) for item in raw_devices})
        except (TypeError, ValueError):
            raise DestinationError("device_ids must be a list of device ids.") from None
        unknown = [item for item in chosen if item not in device_ids]
        if unknown:
            raise DestinationError(f"Unknown device id: {unknown[0]}.")
        if not chosen:
            raise DestinationError("Choose at least one device, or all devices.")
        devices_json = json.dumps(chosen)
    return {
        "name": name,
        "kind": kind,
        "enabled": bool(enabled),
        "config_json": json.dumps(config, ensure_ascii=False, separators=(",", ":")),
        "device_ids_json": devices_json,
    }


def public_fields(row: dict[str, Any]) -> dict[str, Any]:
    """A destination as the dashboard sees it: secrets masked."""
    config = json.loads(row.get("config_json") or "{}")
    for field in SECRET_FIELDS.get(row["kind"], ()):
        if config.get(field):
            config[field] = SECRET_MASK
    return {
        "id": row["id"],
        "name": row["name"],
        "kind": row["kind"],
        "enabled": bool(row["enabled"]),
        "config": config,
        "device_ids": json.loads(row["device_ids_json"]) if row.get("device_ids_json") else None,
        "created_at": row["created_at"],
        "last_attempt_at": row.get("last_attempt_at"),
        "last_success_at": row.get("last_success_at"),
        "last_status": row.get("last_status"),
        "last_error": row.get("last_error"),
    }


def applies_to(row: dict[str, Any], device_id: int | None) -> bool:
    if not row["enabled"]:
        return False
    if not row.get("device_ids_json"):
        return True
    return device_id is not None and device_id in json.loads(row["device_ids_json"])


# --------------------------------------------------------------------------- payloads


def event_payload(item: dict[str, Any], hub_url: str | None) -> dict[str, Any]:
    return {
        "event": "transcription.created",
        "transcription": {
            "id": item.get("id"),
            "created_at": item.get("created_at"),
            "text": item.get("text") or "",
            "raw_text": item.get("raw_text"),
            "title": item.get("title"),
            "tags": item.get("tags") or [],
            "device": {
                "id": item.get("device_id"),
                "name": item.get("device_name") or "Deleted device",
                "kind": item.get("device_kind"),
            },
            "detected_language": item.get("detected_language"),
            "task": item.get("task"),
            "audio_duration_s": item.get("audio_duration_s"),
            "processing_ms": item.get("processing_ms"),
            "model": item.get("model"),
            "endpoint": item.get("endpoint"),
            "cleanup_status": item.get("cleanup_status"),
        },
        "hub": {"version": __version__, "url": hub_url},
    }


def _local(created_at: str | None) -> datetime:
    try:
        parsed = datetime.strptime(str(created_at), "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    except ValueError:
        parsed = datetime.now(timezone.utc)
    return parsed.astimezone()


def _safe_name(value: str, fallback: str) -> str:
    cleaned = _UNSAFE_FILENAME.sub(" ", value or "").strip(" .")
    cleaned = " ".join(cleaned.split())[:60].strip(" .")
    return cleaned or fallback


def markdown_target(config: dict[str, Any], event: dict[str, Any]) -> tuple[Path, str, bool]:
    """(file path, text to write, append?) for a markdown destination."""
    item = event["transcription"]
    when = _local(item.get("created_at"))
    folder = Path(config["folder"])
    device = item["device"]["name"]
    if config.get("per_device"):
        folder = folder / _safe_name(device, "Device")
    tags = " ".join("#" + tag.replace(" ", "-") for tag in item.get("tags") or [])
    title = item.get("title")
    if config.get("layout") == "note":
        words = title or " ".join((item["text"] or "").split()[:8])
        name = f"{when:%Y-%m-%d %H%M} {_safe_name(words, 'Note')}.md"
        front = [
            "---",
            f"created: {when.isoformat(timespec='seconds')}",
            f"device: {json.dumps(device, ensure_ascii=False)}",
            f"whisper_hub_id: {item.get('id')}",
        ]
        if item.get("tags"):
            front.append(f"tags: {json.dumps(item['tags'], ensure_ascii=False)}")
        front.append("---")
        body = "\n".join(front) + "\n\n" + (f"# {title}\n\n" if title else "") + item["text"].strip() + "\n"
        if tags:
            body += "\n" + tags + "\n"
        return folder / name, body, False
    heading = f"## {when:%H:%M} · {device}" + (f" — {title}" if title else "")
    entry = heading + "\n\n" + item["text"].strip() + "\n" + (f"\n{tags}\n" if tags else "") + "\n"
    return folder / f"{when:%Y-%m-%d}.md", entry, True


# --------------------------------------------------------------------------- delivery


class Forwarder:
    """Schedules background deliveries and records the outcome per destination."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._tasks: set[asyncio.Task[Any]] = set()
        self._file_lock = threading.Lock()
        self.client_factory = lambda: httpx.AsyncClient(timeout=TIMEOUT_SECONDS)

    def dispatch(self, item: dict[str, Any] | None, hub_url: str | None) -> int:
        """Queue deliveries for a stored transcript; returns how many were scheduled."""
        if not item or not (item.get("text") or "").strip():
            return 0
        try:
            destinations = [row for row in self.db.list_destinations() if applies_to(row, item.get("device_id"))]
        except Exception:
            logger.exception("could not load forwarding destinations")
            return 0
        if not destinations:
            return 0
        event = event_payload(item, hub_url)
        for row in destinations:
            task = asyncio.get_running_loop().create_task(self._deliver_with_retries(row, event))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        return len(destinations)

    async def drain(self) -> None:
        """Wait for scheduled deliveries (tests and shutdown)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def _deliver_with_retries(self, row: dict[str, Any], event: dict[str, Any]) -> None:
        error: str | None = None
        attempts = RETRY_DELAYS if row["kind"] != "markdown" else RETRY_DELAYS[:1]
        for delay in attempts:
            if delay:
                await asyncio.sleep(delay)
            ok, error, retry = await self.deliver(row, event)
            if ok:
                await asyncio.to_thread(self.db.record_delivery, row["id"], ok=True, error=None)
                return
            if not retry:
                break
        logger.warning("forwarding to destination %s failed: %s", row["id"], error)
        await asyncio.to_thread(self.db.record_delivery, row["id"], ok=False, error=error)

    async def deliver(self, row: dict[str, Any], event: dict[str, Any]) -> tuple[bool, str | None, bool]:
        """One attempt. Returns (ok, error, worth retrying)."""
        config = json.loads(row["config_json"])
        try:
            if row["kind"] == "webhook":
                return await self._webhook(config, event)
            if row["kind"] == "ntfy":
                return await self._ntfy(config, event)
            if row["kind"] == "markdown":
                await asyncio.to_thread(self._markdown, config, event)
                return True, None, False
        except httpx.HTTPError as exc:
            return False, f"{type(exc).__name__}: {exc}"[:300], True
        except OSError as exc:
            return False, f"{type(exc).__name__}: {exc.strerror or exc}"[:300], False
        return False, f"unknown destination type {row['kind']}", False

    async def _webhook(self, config: dict[str, Any], event: dict[str, Any]) -> tuple[bool, str | None, bool]:
        body = json.dumps(event, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"whisper-hub/{__version__}",
            "X-Whub-Event": event["event"],
            "X-Whub-Delivery": secrets.token_hex(8),
        }
        if config.get("secret"):
            digest = hmac.new(config["secret"].encode("utf-8"), body, hashlib.sha256).hexdigest()
            headers["X-Whub-Signature"] = f"sha256={digest}"
        async with self.client_factory() as client:
            response = await client.post(config["url"], content=body, headers=headers)
        if 200 <= response.status_code < 300:
            return True, None, False
        return False, f"HTTP {response.status_code}", response.status_code >= 500 or response.status_code == 429

    async def _ntfy(self, config: dict[str, Any], event: dict[str, Any]) -> tuple[bool, str | None, bool]:
        item = event["transcription"]
        title = item.get("title") or f"{item['device']['name']} · Whisper Hub"
        message = (item["text"] or "").strip()
        if len(message) > 3900:
            message = message[:3899] + "…"
        payload = {
            "topic": config["topic"],
            "title": title[:200],
            "message": message,
            "priority": int(config.get("priority") or 3),
            "tags": ["microphone", *[tag for tag in item.get("tags") or []][:4]],
        }
        headers = {"User-Agent": f"whisper-hub/{__version__}"}
        if config.get("token"):
            headers["Authorization"] = f"Bearer {config['token']}"
        async with self.client_factory() as client:
            # JSON publishing to the server root keeps UTF-8 titles intact.
            response = await client.post(config["server"].rstrip("/") + "/", json=payload, headers=headers)
        if 200 <= response.status_code < 300:
            return True, None, False
        return False, f"HTTP {response.status_code}", response.status_code >= 500 or response.status_code == 429

    def _markdown(self, config: dict[str, Any], event: dict[str, Any]) -> None:
        path, text, append = markdown_target(config, event)
        with self._file_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            if append:
                new_file = not path.exists()
                with path.open("a", encoding="utf-8") as handle:
                    if new_file:
                        handle.write(f"# {path.stem}\n\n")
                    handle.write(text)
                return
            target = path
            counter = 2
            while target.exists():
                target = path.with_name(f"{path.stem} ({counter}){path.suffix}")
                counter += 1
            target.write_text(text, encoding="utf-8")

    async def test(self, row: dict[str, Any], hub_url: str | None) -> tuple[bool, str | None]:
        """Send a sample event; markdown folders are only checked for writability."""
        if row["kind"] == "markdown":
            config = json.loads(row["config_json"])
            folder = Path(config["folder"])
            try:
                probe = folder / f".whisper-hub-test-{secrets.token_hex(4)}"
                await asyncio.to_thread(probe.write_text, "test", encoding="utf-8")
                await asyncio.to_thread(probe.unlink)
            except OSError as exc:
                return False, f"{type(exc).__name__}: {exc.strerror or exc}"
            return True, None
        sample = {
            "id": 0,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "text": "This is a test message from Whisper Hub.",
            "device_id": None,
            "device_name": "Whisper Hub test",
            "device_kind": "web",
            "detected_language": "en",
            "task": "transcribe",
            "endpoint": "test",
            "tags": [],
        }
        ok, error, _ = await self.deliver(row, event_payload(sample, hub_url))
        return ok, error


# --------------------------------------------------------------------------- routes


def register(app: Any) -> None:
    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

    def _device_ids(request: Request) -> set[int]:
        return {device["id"] for device in request.app.state.db.list_devices() if not device["deleted"]}

    def _get(request: Request, destination_id: int) -> dict[str, Any]:
        row = request.app.state.db.get_destination(destination_id)
        if row is None:
            raise ApiError(404, "Destination not found.", code="not_found")
        return row

    @admin.get("/destinations")
    async def list_destinations(request: Request) -> dict[str, Any]:
        rows = await asyncio.to_thread(request.app.state.db.list_destinations)
        return {"destinations": [public_fields(row) for row in rows], "kinds": list(KINDS)}

    @admin.post("/destinations")
    async def create_destination(request: Request) -> dict[str, Any]:
        from .app import _json_body

        payload = await _json_body(request)
        db = request.app.state.db
        if len(db.list_destinations()) >= MAX_DESTINATIONS:
            raise ApiError(400, f"Use at most {MAX_DESTINATIONS} destinations.", code="too_many")
        try:
            fields = await asyncio.to_thread(
                validate_destination, payload, None, device_ids=_device_ids(request)
            )
        except DestinationError as exc:
            raise ApiError(400, str(exc), code="invalid_destination") from None
        row = await asyncio.to_thread(lambda: db.create_destination(**fields))
        return {"destination": public_fields(row)}

    @admin.patch("/destinations/{destination_id}")
    async def update_destination(request: Request, destination_id: int) -> dict[str, Any]:
        from .app import _json_body

        payload = await _json_body(request)
        existing = _get(request, destination_id)
        try:
            fields = await asyncio.to_thread(
                validate_destination, payload, existing, device_ids=_device_ids(request)
            )
        except DestinationError as exc:
            raise ApiError(400, str(exc), code="invalid_destination") from None
        row = await asyncio.to_thread(
            lambda: request.app.state.db.update_destination(destination_id, **fields)
        )
        assert row is not None
        return {"destination": public_fields(row)}

    @admin.delete("/destinations/{destination_id}")
    async def delete_destination(request: Request, destination_id: int) -> dict[str, Any]:
        _get(request, destination_id)
        await asyncio.to_thread(request.app.state.db.delete_destination, destination_id)
        return {"ok": True}

    @admin.post("/destinations/{destination_id}/test")
    async def test_destination(request: Request, destination_id: int) -> dict[str, Any]:
        from .app import hub_url

        row = _get(request, destination_id)
        ok, error = await request.app.state.forwarder.test(row, hub_url(request.app))
        await asyncio.to_thread(request.app.state.db.record_delivery, destination_id, ok=ok, error=error)
        updated = _get(request, destination_id)
        return {"ok": ok, "error": error, "destination": public_fields(updated)}

    app.include_router(admin)
