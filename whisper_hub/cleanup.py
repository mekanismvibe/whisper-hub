"""Optional LLM pass over a finished transcript: fillers out, punctuation and slips fixed.

The hub talks to any OpenAI-compatible ``/chat/completions`` endpoint, which covers a
local server (Ollama, llama.cpp, LM Studio) as well as hosted APIs. It is off by
default, never blocks a dictation on failure (the raw transcript is returned instead),
and never logs the transcript, the key or the custom headers.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from .config import CLEANUP_DEFAULT_BASE_URLS, CLEANUP_DEFAULT_MODELS, Config

logger = logging.getLogger(__name__)

APPLIED = "applied"
FAILED = "failed"
SKIPPED = "skipped"
OFF = "off"

# Longer transcripts are left alone: the cost and latency of a rewrite are not worth it
# for a single dictation, and the raw text is still returned.
MAX_INPUT_CHARS = 20_000


# Per-request cleanup choices (the ``cleanup`` form field).
MODE_ON = "on"
MODE_OFF = "off"

# ``CleanupOutcome.warning`` codes: a request asked for something the hub could not do.
WARN_UNKNOWN_PROFILE = "unknown_cleanup_profile"
WARN_NOT_CONFIGURED = "cleanup_not_configured"

# Status values of the ``reasoning`` field: whether the thinking level reached the model.
REASONING_DEFAULT = "default"  # nothing was sent; the model used its own default
REASONING_SENT = "sent"  # the endpoint accepted reasoning_effort
REASONING_UNSUPPORTED = "unsupported"  # the endpoint rejected it; sent without

# The thinking setting as it goes on the wire. "off" must be said out loud: reasoning
# models think by default, so leaving the field out is not the same as no thinking.
_WIRE_EFFORT = {"off": "none", "default": None}


@dataclass(frozen=True)
class CleanupOutcome:
    text: str
    status: str
    model: str | None = None
    ms: int | None = None
    error: str | None = None
    reasoning: str | None = None
    # The named profile whose prompt was used (None for the main prompt).
    profile: str | None = None
    warning: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "model": self.model,
            "ms": self.ms,
            "error": self.error,
            "reasoning": self.reasoning,
            "profile": self.profile,
            "warning": self.warning,
        }


def _extract_text(payload: Any) -> str:
    """Pull the assistant message out of a chat-completions response."""
    if not isinstance(payload, dict):
        return ""
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):  # some servers return [{type: text, text: ...}]
        content = "".join(
            str(part.get("text") or "") for part in content if isinstance(part, dict)
        )
    text = str(content or "").strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        # A model that wrapped the answer in a code fence.
        text = text[3:-3].strip()
        if "\n" in text and text.split("\n", 1)[0].strip().lower() in {"text", "plaintext"}:
            text = text.split("\n", 1)[1].strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        # A model that quoted the whole answer.
        text = text[1:-1].strip()
    return text


class TextCleaner:
    """Cleans one transcript with the configured OpenAI-compatible chat endpoint."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.enabled = bool(config.cleanup_enabled)
        self.provider = config.cleanup_provider
        self.base_url = config.cleanup_base_url or CLEANUP_DEFAULT_BASE_URLS.get(
            self.provider, ""
        )
        self.model = config.cleanup_model or CLEANUP_DEFAULT_MODELS.get(self.provider, "")
        self.api_key = config.cleanup_api_key
        self.timeout = float(config.cleanup_timeout_seconds)
        self.reasoning = (config.cleanup_reasoning_effort or "off").strip().lower()
        self.wire_effort: str | None = _WIRE_EFFORT.get(self.reasoning, self.reasoning)
        # Set once the endpoint rejects reasoning_effort, so later requests skip it
        # instead of paying for a failed round trip each time. A settings change
        # builds a new cleaner, which tries again.
        self.reasoning_rejected = False
        self.prompt = config.cleanup_prompt
        self.profiles: dict[str, str] = _profile_map(config.cleanup_profiles)
        self.headers: tuple[tuple[str, str], ...] = tuple(
            (str(item.get("name") or ""), str(item.get("value") or ""))
            for item in _header_items(config.cleanup_headers)
        )

    @property
    def endpoint(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return f"{base}/chat/completions"

    def request_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        # Custom headers last: they may deliberately override the defaults above.
        for name, value in self.headers:
            if name:
                headers[name] = value
        return headers

    def request_body(
        self, text: str, *, reasoning: bool = True, prompt: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt or self.prompt},
                {"role": "user", "content": text},
            ],
            "temperature": 0.2,
            "stream": False,
        }
        if reasoning and self.wire_effort is not None:
            body["reasoning_effort"] = self.wire_effort
        return body

    async def _post(self, text: str, *, reasoning: bool, prompt: str | None = None) -> Any:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                self.endpoint,
                headers=self.request_headers(),
                json=self.request_body(text, reasoning=reasoning, prompt=prompt),
            )
            response.raise_for_status()
            return response.json()

    async def clean(
        self,
        text: str,
        *,
        mode: str | None = None,
        profile: str | None = None,
        words: str | None = None,
    ) -> CleanupOutcome:
        """Clean ``text``. ``mode`` (on/off) and ``profile`` are a request's own choices.

        ``off`` skips cleanup. ``on`` or a known profile run it even when cleanup is off
        in the settings, as long as a cleanup model is configured. An unknown profile
        falls back to the main prompt and reports a warning instead of failing the
        dictation. ``words`` lists dictionary words the model must not respell.
        """
        if mode == MODE_OFF:
            return CleanupOutcome(text, OFF)
        forced = mode == MODE_ON
        prompt = self.prompt
        used_profile: str | None = None
        warning: str | None = None
        if profile:
            key = profile.strip().lower()
            if key == "default":
                forced = True
            elif key in self.profiles:
                forced = True
                prompt = self.profiles[key]
                used_profile = key
            else:
                warning = WARN_UNKNOWN_PROFILE
        if not (self.enabled or (forced and self.config.cleanup_model)):
            if forced and warning is None:
                warning = WARN_NOT_CONFIGURED
            return CleanupOutcome(text, OFF, warning=warning)
        if not text.strip():
            return CleanupOutcome(text, SKIPPED, profile=used_profile, warning=warning)
        if len(text) > MAX_INPUT_CHARS:
            return CleanupOutcome(text, SKIPPED, model=self.model, profile=used_profile, warning=warning)
        if words:
            prompt = f"{prompt}\n\nKeep these names and terms spelled exactly like this: {words}"
        started = time.perf_counter()
        if self.wire_effort is None:
            reasoning = REASONING_DEFAULT
        elif self.reasoning_rejected:
            reasoning = REASONING_UNSUPPORTED
        else:
            reasoning = REASONING_SENT
        try:
            try:
                payload = await self._post(
                    text, reasoning=reasoning == REASONING_SENT, prompt=prompt
                )
            except httpx.HTTPStatusError as exc:
                # A model that does not know ``reasoning_effort`` answers 400/422. That is
                # a property of the endpoint, not of the transcript: retry once without it
                # so the thinking setting never breaks cleanup on servers that lack it.
                if reasoning != REASONING_SENT or exc.response.status_code not in (400, 422):
                    raise
                logger.info(
                    "cleanup endpoint rejected reasoning_effort (HTTP %s); retrying without it",
                    exc.response.status_code,
                )
                payload = await self._post(text, reasoning=False, prompt=prompt)
                reasoning = REASONING_UNSUPPORTED
                self.reasoning_rejected = True
            cleaned = _extract_text(payload)
        except Exception as exc:
            # Only the exception type is logged: never the transcript, key or headers.
            logger.warning("text cleanup failed (%s); returning the raw transcript", type(exc).__name__)
            return CleanupOutcome(
                text,
                FAILED,
                model=self.model,
                ms=int((time.perf_counter() - started) * 1000),
                error=type(exc).__name__,
                reasoning=reasoning,
                profile=used_profile,
                warning=warning,
            )
        if not cleaned:
            logger.warning("text cleanup returned no text; returning the raw transcript")
            return CleanupOutcome(
                text,
                FAILED,
                model=self.model,
                ms=int((time.perf_counter() - started) * 1000),
                error="EmptyResponse",
                reasoning=reasoning,
                profile=used_profile,
                warning=warning,
            )
        return CleanupOutcome(
            cleaned,
            APPLIED,
            model=self.model,
            ms=int((time.perf_counter() - started) * 1000),
            reasoning=reasoning,
            profile=used_profile,
            warning=warning,
        )


def _profile_map(stored: str) -> dict[str, str]:
    try:
        items = json.loads(stored or "[]")
    except (TypeError, ValueError):
        return {}
    if not isinstance(items, list):
        return {}
    profiles: dict[str, str] = {}
    for item in items:
        if isinstance(item, dict):
            name = str(item.get("name") or "").strip().lower()
            prompt = str(item.get("prompt") or "").strip()
            if name and prompt:
                profiles[name] = prompt
    return profiles


def _header_items(stored: str) -> list[dict[str, Any]]:
    try:
        items = json.loads(stored or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []
