"""Notes on top of the history: edit text, titles, stars, tags and markdown export."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request

from .auth import require_admin, require_device
from .errors import ApiError

MAX_TAGS = 20
MAX_TAG_LENGTH = 40
MAX_TITLE_LENGTH = 200
MAX_TEXT_LENGTH = 100_000
_TAG = re.compile(r"^[\w][\w \-/.]*$", re.UNICODE)


def clean_tags(value: Any) -> list[str]:
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list):
        raise ApiError(400, "Tags must be a list of names.", code="invalid_tags")
    tags: list[str] = []
    seen: set[str] = set()
    for raw in value:
        if not isinstance(raw, str):
            raise ApiError(400, "Tags must be text.", code="invalid_tags")
        tag = " ".join(raw.strip().lstrip("#").split())
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise ApiError(400, f"Tags must be {MAX_TAG_LENGTH} characters or fewer.", code="invalid_tags")
        if not _TAG.match(tag):
            raise ApiError(
                400, f"'{tag}' is not a valid tag. Use letters, digits, spaces, - / . or _.", code="invalid_tags"
            )
        if tag.lower() in seen:
            continue
        seen.add(tag.lower())
        tags.append(tag)
    if len(tags) > MAX_TAGS:
        raise ApiError(400, f"Use at most {MAX_TAGS} tags per note.", code="invalid_tags")
    return tags


def _local(value: str | None) -> datetime:
    try:
        parsed = datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    except ValueError:
        parsed = datetime.now(timezone.utc)
    return parsed.astimezone()


def markdown_entry(item: dict[str, Any]) -> str:
    when = _local(item.get("created_at"))
    heading = f"### {when:%H:%M} · {item.get('device_name') or 'Deleted device'}"
    if item.get("title"):
        heading += f" — {item['title']}"
    if item.get("starred"):
        heading += " ★"
    lines = [heading, "", (item.get("text") or "").strip(), ""]
    if item.get("tags"):
        lines += [" ".join("#" + tag.replace(" ", "-") for tag in item["tags"]), ""]
    return "\n".join(lines) + "\n"


def markdown_chunks(pages: Iterable[list[dict[str, Any]]], title: str) -> Iterator[str]:
    """History as one markdown document, grouped by local day, streamed page by page."""
    yield f"# {title}\n\n"
    current_day = None
    for page in pages:
        out: list[str] = []
        for item in page:
            day = f"{_local(item.get('created_at')):%Y-%m-%d (%A)}"
            if day != current_day:
                current_day = day
                out.append(f"## {day}\n\n")
            out.append(markdown_entry(item))
        if out:
            yield "".join(out)


def note_changes(payload: dict[str, Any]) -> dict[str, Any]:
    """Validated note edits (text, title, starred, tags) from a JSON body."""
    changes: dict[str, Any] = {}
    if "text" in payload:
        text = payload["text"]
        if not isinstance(text, str) or not text.strip():
            raise ApiError(400, "The note text cannot be empty.", code="invalid_text")
        if len(text) > MAX_TEXT_LENGTH:
            raise ApiError(400, "The note text is too long.", code="invalid_text")
        changes["text"] = text.strip()
    if "title" in payload:
        title = payload["title"]
        if title is not None and not isinstance(title, str):
            raise ApiError(400, "The title must be text.", code="invalid_title")
        title = " ".join((title or "").split())
        if len(title) > MAX_TITLE_LENGTH:
            raise ApiError(400, f"Titles must be {MAX_TITLE_LENGTH} characters or fewer.", code="invalid_title")
        changes["title"] = title
    if "starred" in payload:
        if not isinstance(payload["starred"], bool):
            raise ApiError(400, "starred must be true or false.", code="invalid_starred")
        changes["starred"] = payload["starred"]
    if "tags" in payload:
        changes["tags"] = clean_tags(payload["tags"])
    unknown = set(payload) - {"text", "title", "starred", "tags"}
    if unknown:
        raise ApiError(400, f"Unknown field: {', '.join(sorted(unknown))}.", code="invalid_field")
    return changes


def _starred_value(value: Any) -> Any:
    """Shortcuts may send a boolean as the text "true"/"false"; accept both."""
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    return value


def device_note(item: dict[str, Any]) -> dict[str, Any]:
    """The fields a device sees of its own note."""
    return {
        "id": item["id"],
        "text": item.get("text"),
        "raw_text": item.get("raw_text") or item.get("text"),
        "title": item.get("title"),
        "tags": item.get("tags") or [],
        "starred": bool(item.get("starred")),
        "created_at": item.get("created_at"),
        "edited_at": item.get("edited_at"),
    }


def register(app: FastAPI) -> None:
    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

    @admin.patch("/transcriptions/{row_id}")
    async def update_transcription(request: Request, row_id: int) -> dict[str, Any]:
        from .app import _json_body

        changes = note_changes(await _json_body(request))
        item = await asyncio.to_thread(request.app.state.db.update_transcription, row_id, **changes)
        if item is None:
            raise ApiError(404, "Transcription not found.", code="not_found")
        return item

    @admin.get("/tags")
    async def list_tags(request: Request) -> dict[str, Any]:
        return {"tags": await asyncio.to_thread(request.app.state.db.list_tags)}

    app.include_router(admin)

    # A device's own notes, for clients that act on a transcript after it comes back
    # (an Apple Shortcut's "Save as note" or "Without cleanup", for example).
    device_api = APIRouter(prefix="/v1/notes")

    @device_api.post("")
    async def create_note(request: Request, device: dict[str, Any] = Depends(require_device)) -> dict[str, Any]:
        from .app import _json_body, store_transcription
        from .engine import TranscriptionResult

        payload = await _json_body(request)
        if "starred" in payload:
            payload["starred"] = _starred_value(payload["starred"])
        if "text" not in payload:
            raise ApiError(400, "Send the note text in 'text'.", code="invalid_text")
        changes = note_changes(payload)
        text = changes.pop("text")
        result = TranscriptionResult(
            text=text, detected_language="", language_probability=None, task="transcribe", duration_s=None
        )
        # No audio was decoded: no processing time, so latency stats stay honest.
        row = await store_transcription(
            request.app,
            device["id"],
            result,
            None,  # type: ignore[arg-type]
            "note",
            user_agent=request.headers.get("user-agent"),
            note={key: value for key, value in changes.items() if value not in (None, "", [], False)},
        )
        if row is None:
            raise ApiError(500, "The note could not be saved.", type_="server_error", code="store_failed")
        return device_note(row)

    @device_api.patch("/{row_id}")
    async def update_note(
        request: Request, row_id: int, device: dict[str, Any] = Depends(require_device)
    ) -> dict[str, Any]:
        from .app import _json_body

        payload = await _json_body(request)
        if "starred" in payload:
            payload["starred"] = _starred_value(payload["starred"])
        changes = note_changes(payload)
        db = request.app.state.db
        current = await asyncio.to_thread(db.get_transcription, row_id)
        # Another device's note looks exactly like a missing one.
        if current is None or current.get("device_id") != device["id"]:
            raise ApiError(404, "Note not found.", code="not_found")
        item = await asyncio.to_thread(db.update_transcription, row_id, **changes)
        if item is None:
            raise ApiError(404, "Note not found.", code="not_found")
        return device_note(item)

    app.include_router(device_api)
