"""The shared dictionary: words the hub always writes the user's way.

A speech model can only be hinted at a spelling, and Parakeet takes no hints at all, so
the dictionary works on the text itself. Each entry is a word plus the ways the model
tends to mishear it; both are replaced by the word as written. The words are also passed
on as hints where that is possible: Whisper hotwords and the text cleanup prompt.

The dictionary belongs to the hub, not to one device: a word taught on the phone is
known on the laptop too.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request

from .auth import require_device
from .engine import TranscriptionResult
from .errors import ApiError

MAX_ENTRIES = 500
MAX_WORD_LENGTH = 80
MAX_SOUNDS_LIKE = 10
# Hints share the model's prompt window with the transcript itself, so they are capped.
MAX_HINT_CHARS = 1000

_SEPARATORS = re.compile(r"[ \-]+")
# Places where a recognizer may write one word as two: "TinyASR" -> "tiny ASR", "Qwen4" -> "Qwen 4".
_JOINTS = re.compile(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])|(?<=[a-z])(?=[A-Z])")


def _key(text: str) -> str:
    """What makes two spellings the same: letters and digits, not case, spaces or hyphens."""
    return _SEPARATORS.sub("", text).casefold()


def _word_pattern(word: str) -> str:
    parts = [part for chunk in _SEPARATORS.split(word) for part in _JOINTS.split(chunk) if part]
    return r"[ \-]*".join(re.escape(part) for part in parts)


def _heard_pattern(heard: str) -> str:
    return r"[ \-]+".join(re.escape(part) for part in _SEPARATORS.split(heard) if part)


class Dictionary:
    """An immutable, compiled view of the entries; rebuilt whenever they change."""

    def __init__(self, entries: Iterable[dict[str, Any]] = ()) -> None:
        self.entries = list(entries)
        self.words = [entry["word"] for entry in self.entries]
        self._lookup: dict[str, str] = {}
        sources: list[tuple[int, str]] = []
        for entry in self.entries:
            for heard in entry["sounds_like"]:
                self._lookup[_key(heard)] = entry["word"]
                sources.append((len(heard), _heard_pattern(heard)))
        for word in self.words:
            self._lookup[_key(word)] = word
            sources.append((len(word), _word_pattern(word)))
        # Longest first and in a single pass: a word that contains one of its own
        # misspellings is matched whole, so applying the dictionary twice is harmless.
        sources.sort(key=lambda item: item[0], reverse=True)
        self._pattern = (
            re.compile(r"(?<!\w)(?:" + "|".join(p for _, p in sources) + r")(?!\w)", re.IGNORECASE)
            if sources
            else None
        )

    def _replace(self, match: re.Match[str]) -> str:
        found = match.group(0)
        word = self._lookup.get(_key(found))
        if word is None:
            return found
        if word.islower() and found.casefold() == word.casefold():
            # An entry in lower case says nothing about capitals: keep "Kubectl" at the
            # start of a sentence.
            return found
        return word

    def apply(self, text: str) -> str:
        if self._pattern is None or not text:
            return text
        return self._pattern.sub(self._replace, text)

    def apply_result(self, result: TranscriptionResult) -> None:
        """Correct a transcript in place, including the segments used for subtitles."""
        if self._pattern is None:
            return
        result.text = self.apply(result.text)
        for segment in result.segments:
            if segment.get("text"):
                segment["text"] = self.apply(segment["text"])

    def hints(self, vocabulary: str | None) -> str | None:
        """``vocabulary`` plus as many dictionary words as fit, for engines that take hints."""
        hints = (vocabulary or "").strip()
        for word in self.words:
            joined = f"{hints.rstrip(', ')}, {word}" if hints else word
            if len(joined) > MAX_HINT_CHARS:
                break
            hints = joined
        return hints or None


# --------------------------------------------------------------------------- validation


def _clean_term(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ApiError(400, f"{label} must be text.", code="invalid_word")
    term = " ".join(value.split())
    if len(term) > MAX_WORD_LENGTH:
        raise ApiError(400, f"{label} must be {MAX_WORD_LENGTH} characters or fewer.", code="invalid_word")
    if term and not any(char.isalnum() for char in term):
        raise ApiError(400, f"{label} needs at least one letter or digit.", code="invalid_word")
    return term


def _clean_word(value: Any) -> str:
    word = _clean_term(value, "The word")
    if not word:
        raise ApiError(400, "Enter a word.", code="invalid_word")
    return word


def _clean_sounds_like(value: Any, word: str) -> list[str]:
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list):
        raise ApiError(400, "sounds_like must be a list.", code="invalid_word")
    heard: list[str] = []
    automatic = re.compile(_word_pattern(word), re.IGNORECASE)
    seen: set[str] = set()
    for raw in value:
        term = _clean_term(raw, "Each 'heard as' entry")
        spelling = _SEPARATORS.sub(" ", term).casefold()
        # The word's own spellings are matched anyway ("tiny asr" for "TinyASR", but not
        # "tiny a s r"), so listing them adds nothing.
        if not term or spelling in seen or automatic.fullmatch(term):
            continue
        seen.add(spelling)
        heard.append(term)
    if len(heard) > MAX_SOUNDS_LIKE:
        raise ApiError(400, f"Use at most {MAX_SOUNDS_LIKE} 'heard as' entries per word.", code="invalid_word")
    return heard


def _check_conflicts(
    entries: list[dict[str, Any]], word: str, sounds_like: list[str], *, skip: int | None = None
) -> None:
    """One spelling can only turn into one word."""
    owners: dict[str, str] = {}
    for entry in entries:
        if entry["id"] != skip:
            for term in (entry["word"], *entry["sounds_like"]):
                owners[_key(term)] = entry["word"]
    for term in (word, *sounds_like):
        owner = owners.get(_key(term))
        if owner is not None:
            raise ApiError(409, f"“{term}” already belongs to “{owner}”.", code="word_exists")


# --------------------------------------------------------------------------- endpoints


def register(app: FastAPI) -> None:
    def reload() -> None:
        app.state.dictionary = Dictionary(app.state.db.list_dictionary())

    reload()
    router = APIRouter(prefix="/v1/dictionary", dependencies=[Depends(require_device)])

    # The handlers do not await between reading the entries and writing, so two devices
    # cannot add the same word at the same time.

    @router.get("")
    async def list_words() -> dict[str, Any]:
        return {"object": "list", "data": app.state.dictionary.entries}

    @router.post("")
    async def add_word(request: Request) -> dict[str, Any]:
        from .app import _json_body

        payload = await _json_body(request)
        word = _clean_word(payload.get("word"))
        sounds_like = _clean_sounds_like(payload.get("sounds_like", []), word)
        entries = app.state.dictionary.entries
        if len(entries) >= MAX_ENTRIES:
            raise ApiError(400, f"The dictionary is full ({MAX_ENTRIES} words).", code="dictionary_full")
        _check_conflicts(entries, word, sounds_like)
        entry = app.state.db.create_dictionary_entry(word, json.dumps(sounds_like, ensure_ascii=False))
        reload()
        return entry

    @router.patch("/{entry_id}")
    async def update_word(request: Request, entry_id: int) -> dict[str, Any]:
        from .app import _json_body

        payload = await _json_body(request)
        entries = app.state.dictionary.entries
        current = next((entry for entry in entries if entry["id"] == entry_id), None)
        if current is None:
            raise ApiError(404, "Word not found.", code="not_found")
        word = _clean_word(payload.get("word", current["word"]))
        sounds_like = _clean_sounds_like(payload.get("sounds_like", current["sounds_like"]), word)
        _check_conflicts(entries, word, sounds_like, skip=entry_id)
        entry = app.state.db.update_dictionary_entry(
            entry_id, word, json.dumps(sounds_like, ensure_ascii=False)
        )
        reload()
        return entry

    @router.delete("/{entry_id}")
    async def delete_word(entry_id: int) -> dict[str, Any]:
        if not app.state.db.delete_dictionary_entry(entry_id):
            raise ApiError(404, "Word not found.", code="not_found")
        reload()
        return {"id": entry_id, "deleted": True}

    app.include_router(router)
