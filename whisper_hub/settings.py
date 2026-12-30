"""Runtime settings: env ``WHUB_*`` > SQLite ``settings`` table > built-in default."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import replace
from typing import Any
from urllib.parse import urlparse

from . import catalog
from .config import (
    CLEANUP_DEFAULT_BASE_URLS,
    CLEANUP_DEFAULT_MODELS,
    CLEANUP_PROVIDERS,
    CLEANUP_REASONING_EFFORTS,
    Config,
)
from .db import Database

logger = logging.getLogger(__name__)

# Never sent back to the dashboard: the UI shows the mask and re-posts it to keep a value.
SECRET_MASK = "••••••"
_SENSITIVE_HEADER = re.compile(r"(authorization|api[-_]?key|token|secret|password|cookie)", re.I)
_HEADER_NAME = re.compile(r"^[A-Za-z0-9!#$%&'*+.^_`|~-]{1,64}$")
MAX_CLEANUP_HEADERS = 20
MAX_CLEANUP_PROFILES = 10
_PROFILE_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
# Words a request already uses for something else, so they cannot name a profile.
RESERVED_PROFILE_NAMES = frozenset({"default", "on", "off", "none"})

# Fields that can be changed at runtime in the UI. Host, port and the data
# directory stay environment/CLI only.
SETTING_NAMES: tuple[str, ...] = (
    "model",
    "translate_model",
    "english_engine",
    "device",
    "compute_type",
    "cpu_threads",
    "beam_size",
    "translate_beam_size",
    "max_concurrency",
    "model_idle_unload_seconds",
    "max_upload_mb",
    "non_english",
    "lang_confidence",
    "honor_client_language",
    "public_url",
    "https_url",
    "parakeet_model",
    "max_audio_seconds",
    "default_vocabulary",
    "typing_wpm",
    "cleanup_enabled",
    "cleanup_provider",
    "cleanup_base_url",
    "cleanup_model",
    "cleanup_api_key",
    "cleanup_headers",
    "cleanup_timeout_seconds",
    "cleanup_reasoning_effort",
    "cleanup_prompt",
    "cleanup_profiles",
)

ENGINE_RELOAD_FIELDS = frozenset(
    {
        "model",
        "translate_model",
        "english_engine",
        "device",
        "compute_type",
        "cpu_threads",
        "parakeet_model",
        "non_english",
    }
)

_BUILTIN_DEFAULTS = Config()


class SettingsError(ValueError):
    """A setting value was rejected."""


class EnvLockedError(SettingsError):
    def __init__(self, field: str, env: str) -> None:
        super().__init__(f"{field} is set by {env} and cannot be changed here.")
        self.field = field
        self.env = env


def env_name(field: str) -> str:
    return "WHUB_" + field.upper()


def parse_value(field: str, raw: Any) -> Any:
    """Coerce a DB string or JSON value to the field's Python type."""
    if field in {"honor_client_language", "non_english", "cleanup_enabled"}:
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in {"1", "true", "yes", "on"}
    if field in {"cpu_threads", "beam_size", "translate_beam_size", "max_concurrency", "max_upload_mb", "max_audio_seconds", "typing_wpm"}:
        return int(raw)
    if field in {"model_idle_unload_seconds", "lang_confidence", "cleanup_timeout_seconds"}:
        return float(raw)
    if field == "cleanup_headers":
        return normalize_headers(raw)
    if field == "cleanup_profiles":
        return normalize_profiles(raw)
    if raw is None:
        return ""
    return str(raw).strip()


def serialize_value(field: str, value: Any) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    return str(value)


def normalize_headers(raw: Any) -> str:
    """Canonical JSON for the cleanup header list; the dashboard may post a list or a string."""
    if raw in (None, "", b""):
        return "[]"
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return "[]"
        try:
            raw = json.loads(text)
        except json.JSONDecodeError:
            raise SettingsError("Custom headers must be a JSON list of {name, value} objects.") from None
    if not isinstance(raw, list):
        raise SettingsError("Custom headers must be a JSON list of {name, value} objects.")
    headers: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            raise SettingsError("Each custom header must be an object with a name and a value.")
        name = str(item.get("name") or "").strip()
        value = item.get("value")
        value = "" if value is None else str(value)
        headers.append({"name": name, "value": value})
    return json.dumps(headers, ensure_ascii=False, separators=(",", ":"))


def normalize_profiles(raw: Any) -> str:
    """Canonical JSON for the cleanup profile list; the dashboard may post a list or a string."""
    if raw in (None, "", b""):
        return "[]"
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return "[]"
        try:
            raw = json.loads(text)
        except json.JSONDecodeError:
            raise SettingsError("Cleanup profiles must be a JSON list of {name, prompt} objects.") from None
    if not isinstance(raw, list):
        raise SettingsError("Cleanup profiles must be a JSON list of {name, prompt} objects.")
    profiles: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            raise SettingsError("Each cleanup profile must be an object with a name and a prompt.")
        name = str(item.get("name") or "").strip().lower()
        prompt = str(item.get("prompt") or "").strip()
        profiles.append({"name": name, "prompt": prompt})
    return json.dumps(profiles, ensure_ascii=False, separators=(",", ":"))


def profiles_from_json(stored: str) -> list[dict[str, str]]:
    try:
        items = json.loads(stored or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(items, list):
        return []
    return [
        {"name": str(item.get("name") or ""), "prompt": str(item.get("prompt") or "")}
        for item in items
        if isinstance(item, dict)
    ]


def headers_for_display(stored: str) -> list[dict[str, Any]]:
    """The stored header list with secret values replaced by the mask."""
    try:
        items = json.loads(stored or "[]")
    except json.JSONDecodeError:  # pragma: no cover - stored values are normalized
        return []
    shown: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        secret = bool(_SENSITIVE_HEADER.search(name))
        value = str(item.get("value") or "")
        shown.append({"name": name, "value": SECRET_MASK if secret and value else value, "secret": secret})
    return shown


def _restore_masked_headers(incoming: str, stored: str) -> str:
    """Re-posted masked header values mean 'keep what is stored'."""
    try:
        new_items = json.loads(incoming or "[]")
        old_items = json.loads(stored or "[]")
    except json.JSONDecodeError:  # pragma: no cover - both sides are normalized
        return incoming
    old = {
        str(item.get("name") or "").lower(): str(item.get("value") or "")
        for item in old_items
        if isinstance(item, dict)
    }
    restored: list[dict[str, str]] = []
    for item in new_items if isinstance(new_items, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        value = str(item.get("value") or "")
        if value == SECRET_MASK:
            value = old.get(name.lower(), "")
        restored.append({"name": name, "value": value})
    return json.dumps(restored, ensure_ascii=False, separators=(",", ":"))


def _normalize_url(field: str, value: str) -> str:
    value = (value or "").strip().rstrip("/")
    if not value:
        return ""
    try:
        parsed = urlparse(value)
        parsed.port  # raises on a malformed port
    except ValueError:
        raise SettingsError(f"{field} must be an http:// or https:// URL.") from None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise SettingsError(f"{field} must be an http:// or https:// URL.")
    return value


COMPUTE_TYPES = frozenset(
    {"auto", "default", "int8", "int8_float32", "int8_float16", "int8_bfloat16", "int16",
     "float16", "bfloat16", "float32"}
)


def validate_values(values: dict[str, Any], *, check_models: bool = True) -> dict[str, Any]:
    """Validate a complete effective settings dict; returns the normalized dict."""
    cleaned = dict(values)
    cleaned["model"] = str(cleaned.get("model") or "").strip()
    cleaned["translate_model"] = str(cleaned.get("translate_model") or "").strip()
    cleaned["compute_type"] = str(cleaned.get("compute_type") or "").strip().lower()
    cleaned["english_engine"] = str(cleaned.get("english_engine") or "").strip().lower()
    cleaned["device"] = str(cleaned.get("device") or "").strip().lower()
    if cleaned["compute_type"] not in COMPUTE_TYPES:
        raise SettingsError(f"Compute type must be one of: {', '.join(sorted(COMPUTE_TYPES))}.")
    if cleaned["device"] == "cpu" and "float16" in cleaned["compute_type"]:
        # CTranslate2 refuses fp16 on the CPU, so every model load would fail.
        raise SettingsError("float16 compute types need a CUDA GPU. Use auto or int8 on the CPU.")
    if cleaned["english_engine"] not in {"whisper", "parakeet"}:
        raise SettingsError("English engine must be whisper or parakeet.")
    if cleaned["device"] not in {"auto", "cpu", "cuda"}:
        raise SettingsError("Device must be auto, cpu or cuda.")
    if int(cleaned["beam_size"]) < 1 or int(cleaned["beam_size"]) > 10:
        raise SettingsError("Beam size must be between 1 and 10.")
    if int(cleaned["translate_beam_size"]) < 1 or int(cleaned["translate_beam_size"]) > 10:
        raise SettingsError("Translation beam size must be between 1 and 10.")
    if int(cleaned["cpu_threads"]) < 0:
        raise SettingsError("CPU threads cannot be negative.")
    if not 1 <= int(cleaned["max_concurrency"]) <= 32:
        raise SettingsError("Max concurrency must be between 1 and 32.")
    if float(cleaned["model_idle_unload_seconds"]) < 0:
        raise SettingsError("Idle unload cannot be negative.")
    if not 1 <= int(cleaned["max_upload_mb"]) <= 4096:
        raise SettingsError("Max upload must be between 1 and 4096 MB.")
    if not 0 <= float(cleaned["lang_confidence"]) <= 1:
        raise SettingsError("Language confidence must be between 0 and 1.")
    cleaned["public_url"] = _normalize_url("public_url", str(cleaned.get("public_url") or ""))
    cleaned["https_url"] = _normalize_url("https_url", str(cleaned.get("https_url") or ""))
    if not 0 <= int(cleaned["max_audio_seconds"]) <= 86400:
        raise SettingsError("Max audio length must be between 0 (no limit) and 86400 seconds.")
    cleaned["default_vocabulary"] = " ".join(str(cleaned.get("default_vocabulary") or "").split())
    if len(cleaned["default_vocabulary"]) > 1000:
        raise SettingsError("Default vocabulary must be 1000 characters or fewer.")
    if not 1 <= int(cleaned["typing_wpm"]) <= 300:
        raise SettingsError("Typing speed must be between 1 and 300 words per minute.")
    cleaned["cleanup_provider"] = str(cleaned.get("cleanup_provider") or "local").strip().lower()
    if cleaned["cleanup_provider"] not in CLEANUP_PROVIDERS:
        raise SettingsError("Cleanup provider must be local or api.")
    cleaned["cleanup_base_url"] = _normalize_url(
        "cleanup_base_url", str(cleaned.get("cleanup_base_url") or "")
    )
    cleaned["cleanup_model"] = str(cleaned.get("cleanup_model") or "").strip()
    if len(cleaned["cleanup_model"]) > 200:
        raise SettingsError("Cleanup model must be 200 characters or fewer.")
    cleaned["cleanup_api_key"] = str(cleaned.get("cleanup_api_key") or "").strip()
    if len(cleaned["cleanup_api_key"]) > 500:
        raise SettingsError("Cleanup API key must be 500 characters or fewer.")
    if not 1 <= float(cleaned["cleanup_timeout_seconds"]) <= 120:
        raise SettingsError("Cleanup timeout must be between 1 and 120 seconds.")
    cleaned["cleanup_reasoning_effort"] = (
        str(cleaned.get("cleanup_reasoning_effort") or "off").strip().lower()
    )
    if cleaned["cleanup_reasoning_effort"] not in CLEANUP_REASONING_EFFORTS:
        raise SettingsError(
            f"Thinking must be one of: {', '.join(CLEANUP_REASONING_EFFORTS)}."
        )
    cleaned["cleanup_prompt"] = str(cleaned.get("cleanup_prompt") or "").strip()
    if not cleaned["cleanup_prompt"]:
        raise SettingsError("Cleanup prompt cannot be empty.")
    if len(cleaned["cleanup_prompt"]) > 4000:
        raise SettingsError("Cleanup prompt must be 4000 characters or fewer.")
    profiles = json.loads(normalize_profiles(cleaned.get("cleanup_profiles")))
    if len(profiles) > MAX_CLEANUP_PROFILES:
        raise SettingsError(f"Use at most {MAX_CLEANUP_PROFILES} cleanup profiles.")
    profile_names: set[str] = set()
    for profile in profiles:
        name, profile_prompt = profile["name"], profile["prompt"]
        if not _PROFILE_NAME.match(name):
            raise SettingsError(
                f"'{name or '(empty)'}' is not a valid profile name. Use up to 32 lowercase letters, "
                "digits, - or _."
            )
        if name in RESERVED_PROFILE_NAMES:
            raise SettingsError(f"'{name}' is reserved and cannot name a cleanup profile.")
        if name in profile_names:
            raise SettingsError(f"Cleanup profile '{name}' is listed twice.")
        profile_names.add(name)
        if not profile_prompt:
            raise SettingsError(f"Cleanup profile '{name}' needs a prompt.")
        if len(profile_prompt) > 4000:
            raise SettingsError(f"The prompt of cleanup profile '{name}' must be 4000 characters or fewer.")
    cleaned["cleanup_profiles"] = json.dumps(profiles, ensure_ascii=False, separators=(",", ":"))
    headers = json.loads(normalize_headers(cleaned.get("cleanup_headers")))
    if len(headers) > MAX_CLEANUP_HEADERS:
        raise SettingsError(f"Use at most {MAX_CLEANUP_HEADERS} custom headers.")
    seen: set[str] = set()
    for header in headers:
        name, value = header["name"], header["value"]
        if not _HEADER_NAME.match(name):
            raise SettingsError(f"'{name or '(empty)'}' is not a valid HTTP header name.")
        if "\r" in value or "\n" in value or len(value) > 1024:
            raise SettingsError(f"The value of header '{name}' is too long or contains a line break.")
        if name.lower() in seen:
            raise SettingsError(f"Header '{name}' is listed twice.")
        seen.add(name.lower())
    cleaned["cleanup_headers"] = json.dumps(headers, ensure_ascii=False, separators=(",", ":"))
    if cleaned["cleanup_enabled"] and not cleaned["cleanup_model"]:
        raise SettingsError("Choose a cleanup model before enabling text cleanup.")
    cleaned["parakeet_model"] = str(cleaned.get("parakeet_model") or "").strip()
    if not cleaned["parakeet_model"]:
        raise SettingsError("Parakeet model id cannot be empty.")
    if check_models:
        try:
            if cleaned.get("non_english"):
                catalog.validate_models(cleaned["model"], cleaned["translate_model"])
            elif not cleaned["model"]:
                raise ValueError("Choose a main model.")
        except ValueError as exc:
            raise SettingsError(str(exc)) from None
        if cleaned["device"] == "auto" and "float16" in cleaned["compute_type"]:
            from .engine import cuda_usable

            if not cuda_usable():
                raise SettingsError(
                    "No usable CUDA GPU was found, so float16 compute types would fail. "
                    "Use auto or int8."
                )
    return cleaned


class SettingsStore:
    """Merges the environment, the database and built-in defaults."""

    def __init__(self, config: Config, db: Database) -> None:
        self.base = config
        self.db = db
        self.locked: dict[str, str] = {
            field: name for field in SETTING_NAMES if (name := env_name(field)) in config.env_names
        }

    @property
    def password_from_env(self) -> bool:
        return bool(self.base.admin_password)

    def _base(self, field: str) -> Any:
        return getattr(self.base, field)

    def snapshot(self) -> dict[str, Any]:
        stored = self.db.get_settings()
        values: dict[str, Any] = {}
        for field in SETTING_NAMES:
            base = self._base(field)
            if field in self.locked:
                values[field] = base
                continue
            if field not in stored:
                values[field] = base
                continue
            try:
                values[field] = parse_value(field, stored[field])
            except (TypeError, ValueError):
                logger.warning("ignoring invalid stored setting %s", field)
                values[field] = base
        for field in ("public_url", "https_url"):
            if values.get(field) is None:
                values[field] = ""
        return values

    def effective_config(self, values: dict[str, Any] | None = None) -> Config:
        resolved = validate_values(
            values if values is not None else self.snapshot(), check_models=False
        )
        return replace(self.base, **resolved)

    def update(self, payload: dict[str, Any]) -> Config:
        unknown = set(payload) - set(SETTING_NAMES)
        if unknown:
            raise SettingsError(f"Unknown setting: {', '.join(sorted(unknown))}.")
        payload = dict(payload)
        # The dashboard re-posts masked secrets to mean "keep the stored value".
        if str(payload.get("cleanup_api_key") or "") == SECRET_MASK:
            payload.pop("cleanup_api_key")
        if "cleanup_headers" in payload:
            incoming = normalize_headers(payload["cleanup_headers"])
            stored = str(self.snapshot().get("cleanup_headers") or "[]")
            payload["cleanup_headers"] = _restore_masked_headers(incoming, stored)
        for field, env in self.locked.items():
            if field in payload:
                current = serialize_value(field, self._base(field))
                try:
                    proposed = serialize_value(field, parse_value(field, payload[field]))
                except (TypeError, ValueError):
                    raise SettingsError(f"Invalid value for {field}.") from None
                if proposed != current:
                    raise EnvLockedError(field, env)
        incoming: dict[str, Any] = {}
        for field, raw in payload.items():
            try:
                incoming[field] = parse_value(field, raw)
            except SettingsError:
                raise
            except (TypeError, ValueError):
                raise SettingsError(f"Invalid value for {field}.") from None
        merged = validate_values({**self.snapshot(), **incoming})
        changed = {
            field: serialize_value(field, value)
            for field, value in merged.items()
            if serialize_value(field, value) != serialize_value(field, self.snapshot().get(field))
        }
        if changed:
            self.db.set_settings(changed)
        return self.effective_config(merged)

    def cleanup_overrides(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validated cleanup fields from an unsaved form, with masked secrets resolved.

        Lets the dashboard test a configuration before saving it. Secrets re-posted as
        the mask fall back to what is stored.
        """
        allowed = {
            "cleanup_provider",
            "cleanup_base_url",
            "cleanup_model",
            "cleanup_api_key",
            "cleanup_headers",
            "cleanup_timeout_seconds",
            "cleanup_reasoning_effort",
            "cleanup_prompt",
        }
        incoming: dict[str, Any] = {}
        for field in allowed & set(payload):
            value = payload[field]
            if field == "cleanup_api_key" and str(value or "") == SECRET_MASK:
                continue
            if field == "cleanup_headers":
                stored = str(self.snapshot().get("cleanup_headers") or "[]")
                value = _restore_masked_headers(normalize_headers(value), stored)
            incoming[field] = value
        merged = validate_values({**self.snapshot(), **incoming}, check_models=False)
        return {field: merged[field] for field in allowed}

    def payload(self) -> dict[str, Any]:
        values = self.snapshot()
        # Secrets leave the server masked; re-posting the mask keeps the stored value.
        if values.get("cleanup_api_key"):
            values["cleanup_api_key"] = SECRET_MASK
        values["cleanup_headers"] = headers_for_display(str(values.get("cleanup_headers") or "[]"))
        values["cleanup_profiles"] = profiles_from_json(str(values.get("cleanup_profiles") or "[]"))
        return {
            "values": values,
            "cleanup_defaults": {
                "prompt": _BUILTIN_DEFAULTS.cleanup_prompt,
                "profiles": profiles_from_json(_BUILTIN_DEFAULTS.cleanup_profiles),
                "base_urls": dict(CLEANUP_DEFAULT_BASE_URLS),
                "models": dict(CLEANUP_DEFAULT_MODELS),
            },
            "locked": dict(self.locked),
            "defaults": {field: getattr(_BUILTIN_DEFAULTS, field) for field in SETTING_NAMES},
            "catalog": catalog.catalog_payload(),
            "password_from_env": self.password_from_env,
        }
