"""Hub-specific options a client can add to an audio request.

They arrive as extra multipart form fields (or query parameters, for clients that can
only set a URL) next to the OpenAI ones, which other clients and servers ignore:

``cleanup``          ``on`` / ``off``: run or skip text cleanup for this request
``cleanup_profile``  name of a cleanup profile from Settings (implies ``cleanup=on``)
``title``            title for the stored note
``tags``             comma-separated tags for the stored note
``star``             ``true`` to star the stored note
``save``             ``false`` to keep this transcript out of the history and forwarding

Malformed values are refused with a 400 before any audio is decoded: they are static
parts of a client's configuration, so the first test run shows the mistake.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .cleanup import MODE_OFF, MODE_ON
from .errors import ApiError
from .notes import MAX_TITLE_LENGTH, clean_tags

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}
MAX_PROFILE_LENGTH = 64


def _bool(name: str, value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in _TRUE:
        return True
    if normalized in _FALSE:
        return False
    raise ApiError(400, f"'{name}' must be true or false.", code="invalid_option")


@dataclass(frozen=True)
class RequestOptions:
    cleanup: str | None = None
    cleanup_profile: str | None = None
    title: str | None = None
    tags: tuple[str, ...] | None = None
    starred: bool | None = None
    save: bool = True

    def note_fields(self) -> dict[str, Any]:
        """Fields to set on the stored note right after it is inserted."""
        fields: dict[str, Any] = {}
        if self.title:
            fields["title"] = self.title
        if self.tags:
            fields["tags"] = list(self.tags)
        if self.starred:
            fields["starred"] = True
        return fields


def parse_request_options(fields: Mapping[str, str], query: Mapping[str, str]) -> RequestOptions:
    def get(name: str) -> str | None:
        value = fields.get(name)
        if value is None:
            value = query.get(name)
        if value is None:
            return None
        value = str(value).strip()
        return value or None

    cleanup = get("cleanup")
    if cleanup is not None:
        cleanup = MODE_ON if _bool("cleanup", cleanup) else MODE_OFF
    profile = get("cleanup_profile")
    if profile is not None and len(profile) > MAX_PROFILE_LENGTH:
        raise ApiError(400, "'cleanup_profile' is too long.", code="invalid_option")
    title = get("title")
    if title is not None:
        title = " ".join(title.split())
        if len(title) > MAX_TITLE_LENGTH:
            raise ApiError(
                400,
                f"'title' must be {MAX_TITLE_LENGTH} characters or fewer.",
                code="invalid_option",
            )
    raw_tags = get("tags")
    tags = tuple(clean_tags(raw_tags)) if raw_tags is not None else None
    star = get("star")
    save = get("save")
    return RequestOptions(
        cleanup=cleanup,
        cleanup_profile=profile,
        title=title,
        tags=tags or None,
        starred=_bool("star", star) if star is not None else None,
        save=_bool("save", save) if save is not None else True,
    )
