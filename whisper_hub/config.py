"""Configuration loaded from ``WHUB_*`` environment variables and ``./.env``."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off", ""}

DEVICE_KINDS = ("iphone", "ipad", "mac", "windows", "linux", "android", "web", "other")

# Light cleanup: the speaker's own words, minus fillers and slips.
DEFAULT_CLEANUP_PROMPT = (
    "You clean up speech-to-text transcripts of spoken dictation.\n"
    "Remove filler words and disfluencies (um, uh, er, like, well, you know, I mean, "
    "sort of, basically), false starts and words repeated by mistake.\n"
    "Self-corrections: when the speaker replaces something they just said (\"Tuesday, no "
    "wait, Wednesday\" becomes \"Wednesday\"; \"milk, eggs, sorry I mean oat milk\" becomes "
    "\"oat milk, eggs\"), write only the correction. Keep every other sentence and phrase, "
    "including how the speaker opens.\n"
    "Fix punctuation, capitalisation and obvious slips.\n"
    "Keep the speaker's own wording, order and meaning. Otherwise do not add, remove or summarise "
    "any content, and do not answer questions that appear in the transcript.\n"
    "Reply with the cleaned text only: no quotes, no explanation, no preamble."
)
# A cleanup profile a request can pick with ``cleanup_profile=prompt``: dictated prompts
# for an AI assistant or coding agent.
DEFAULT_PROMPT_PROFILE = (
    "You clean up speech-to-text transcripts of prompts that the speaker is dictating to an AI "
    "assistant or coding agent.\n"
    "Remove filler words and disfluencies, false starts, words repeated by mistake and thinking "
    "aloud that adds nothing (\"okay so\", \"let me think\").\n"
    "Self-corrections: when the speaker replaces something they just said, write only the "
    "correction.\n"
    "Keep every instruction, requirement, constraint, question and detail, in the speaker's "
    "order. Do not add requirements, do not summarise, and never answer or carry out the prompt "
    "yourself.\n"
    "Write file names, commands, code identifiers, URLs, version numbers and product names in "
    "their usual written form (\"app dot py\" becomes app.py).\n"
    "Fix punctuation, capitalisation and obvious slips. Use short paragraphs, and a list only "
    "when the speaker clearly lists several items.\n"
    "Reply with the cleaned prompt only: no quotes, no explanation, no preamble."
)
DEFAULT_CLEANUP_PROFILES = json.dumps(
    [{"name": "prompt", "prompt": DEFAULT_PROMPT_PROFILE}], ensure_ascii=False, separators=(",", ":")
)
CLEANUP_PROVIDERS = ("local", "api")
# How hard the cleanup model should think before answering. "off" asks the model not to
# think (reasoning_effort "none"); "default" sends nothing and leaves it to the model,
# which for many reasoning models means thinking at full effort.
CLEANUP_REASONING_EFFORTS = ("off", "default", "low", "medium", "high")
CLEANUP_DEFAULT_BASE_URLS = {"local": "http://127.0.0.1:11434/v1", "api": "https://api.openai.com/v1"}
CLEANUP_DEFAULT_MODELS = {"local": "llama3.2", "api": "gpt-4o-mini"}


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False
    raise ValueError(f"invalid boolean value: {value!r}")


def _parse_int(value: str | None, default: int, name: str) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {value!r}") from exc


def _parse_float(value: str | None, default: float, name: str) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number, got {value!r}") from exc


def load_dotenv(path: Path) -> dict[str, str]:
    """Read a small ``KEY=VALUE`` .env file. Existing environment wins."""
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return values
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if value[:1] in "\"'" and value and value.find(value[0], 1) > 0:
            # Quoted value, possibly followed by an inline comment: keep only the quoted part.
            value = value[1 : value.find(value[0], 1)]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if key:
            values[key] = value
    return values


@dataclass(frozen=True)
class Config:
    host: str = "0.0.0.0"
    port: int = 8765
    data_dir: Path = field(default_factory=lambda: Path("./data"))
    admin_password: str | None = None
    public_url: str | None = None
    https_url: str | None = None
    model: str = "small"
    translate_model: str = ""
    device: str = "auto"
    compute_type: str = "auto"
    cpu_threads: int = 0
    beam_size: int = 5
    translate_beam_size: int = 5
    max_concurrency: int = 1
    max_upload_mb: int = 100
    model_idle_unload_seconds: float = 0.0
    preload: bool = True
    non_english: bool = False
    honor_client_language: bool = False
    lang_confidence: float = 0.5
    english_engine: str = "whisper"
    parakeet_model: str = "moondream/parakeet-ultra"
    # Longest clip the hub will decode, in seconds (0 disables the cap). A small upload
    # can still decode to hours of audio, so bytes alone are not a safe limit.
    max_audio_seconds: int = 1800
    # Words and names Whisper should spell correctly when a device has no vocabulary of
    # its own (faster-whisper hotwords).
    default_vocabulary: str = ""
    # The user's own typing speed in words per minute, for the "time saved" figure.
    typing_wpm: int = 40
    # Reverse proxies whose X-Forwarded-For header may be trusted for client addresses.
    trusted_proxies: str = "127.0.0.1"
    # Optional LLM pass over the finished transcript (off by default).
    cleanup_enabled: bool = False
    cleanup_provider: str = "local"
    cleanup_base_url: str = ""
    cleanup_model: str = ""
    cleanup_api_key: str = ""
    cleanup_headers: str = ""
    cleanup_timeout_seconds: float = 20.0
    # OpenAI-style ``reasoning_effort`` for models that think before answering.
    cleanup_reasoning_effort: str = "off"
    cleanup_prompt: str = DEFAULT_CLEANUP_PROMPT
    # Named alternative prompts (JSON list of {name, prompt}) a request can pick with the
    # ``cleanup_profile`` form field.
    cleanup_profiles: str = DEFAULT_CLEANUP_PROFILES
    # WHUB_* names that were present in the environment (used to lock settings in the UI).
    env_names: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.port < 1 or self.port > 65535:
            raise ValueError("WHUB_PORT must be between 1 and 65535")
        if self.max_upload_mb < 1:
            raise ValueError("WHUB_MAX_UPLOAD_MB must be at least 1")
        if self.beam_size < 1:
            raise ValueError("WHUB_BEAM_SIZE must be at least 1")
        if self.translate_beam_size < 1:
            raise ValueError("WHUB_TRANSLATE_BEAM_SIZE must be at least 1")
        if self.max_concurrency < 1:
            raise ValueError("WHUB_MAX_CONCURRENCY must be at least 1")
        if self.device not in {"auto", "cpu", "cuda"}:
            raise ValueError("WHUB_DEVICE must be auto, cpu or cuda")
        if self.model_idle_unload_seconds < 0:
            raise ValueError("WHUB_MODEL_IDLE_UNLOAD_SECONDS cannot be negative")
        if not 0 <= self.lang_confidence <= 1:
            raise ValueError("WHUB_LANG_CONFIDENCE must be between 0 and 1")
        if self.english_engine not in {"whisper", "parakeet"}:
            raise ValueError("WHUB_ENGLISH_ENGINE must be whisper or parakeet")
        if not self.parakeet_model.strip():
            raise ValueError("WHUB_PARAKEET_MODEL cannot be empty")
        if self.max_audio_seconds < 0:
            raise ValueError("WHUB_MAX_AUDIO_SECONDS cannot be negative")
        if not 1 <= self.typing_wpm <= 300:
            raise ValueError("WHUB_TYPING_WPM must be between 1 and 300")
        if self.cleanup_provider not in CLEANUP_PROVIDERS:
            raise ValueError("WHUB_CLEANUP_PROVIDER must be local or api")
        if self.cleanup_timeout_seconds <= 0:
            raise ValueError("WHUB_CLEANUP_TIMEOUT_SECONDS must be positive")
        if self.cleanup_reasoning_effort not in CLEANUP_REASONING_EFFORTS:
            raise ValueError(
                "WHUB_CLEANUP_REASONING_EFFORT must be one of: "
                + ", ".join(CLEANUP_REASONING_EFFORTS)
            )
        object.__setattr__(self, "data_dir", Path(self.data_dir))
        object.__setattr__(self, "public_url", (self.public_url or "").rstrip("/") or None)
        object.__setattr__(self, "https_url", (self.https_url or "").rstrip("/") or None)

    @property
    def translate_model_name(self) -> str:
        return self.translate_model.strip() or self.model

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def uses_turbo_without_translator(self) -> bool:
        return "turbo" in self.model.lower() and not self.translate_model.strip()

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, dotenv_path: Path | str | None = None) -> Config:
        if env is None:
            file_values = load_dotenv(Path(dotenv_path) if dotenv_path else Path(".env"))
            merged = {**file_values, **os.environ}
        else:
            merged = env

        def get(name: str) -> str | None:
            return merged.get("WHUB_" + name)

        data_dir = Path(get("DATA_DIR") or "./data")
        return cls(
            host=get("HOST") or "0.0.0.0",
            port=_parse_int(get("PORT"), 8765, "WHUB_PORT"),
            data_dir=data_dir,
            admin_password=(get("ADMIN_PASSWORD") or None),
            public_url=get("PUBLIC_URL") or None,
            https_url=get("HTTPS_URL") or None,
            model=(get("MODEL") or "small").strip(),
            translate_model=(get("TRANSLATE_MODEL") or "").strip(),
            device=(get("DEVICE") or "auto").strip().lower(),
            compute_type=(get("COMPUTE_TYPE") or "auto").strip().lower(),
            cpu_threads=_parse_int(get("CPU_THREADS"), 0, "WHUB_CPU_THREADS"),
            beam_size=_parse_int(get("BEAM_SIZE"), 5, "WHUB_BEAM_SIZE"),
            translate_beam_size=_parse_int(
                get("TRANSLATE_BEAM_SIZE"), 5, "WHUB_TRANSLATE_BEAM_SIZE"
            ),
            max_concurrency=_parse_int(get("MAX_CONCURRENCY"), 1, "WHUB_MAX_CONCURRENCY"),
            max_upload_mb=_parse_int(get("MAX_UPLOAD_MB"), 100, "WHUB_MAX_UPLOAD_MB"),
            model_idle_unload_seconds=_parse_float(
                get("MODEL_IDLE_UNLOAD_SECONDS"), 0.0, "WHUB_MODEL_IDLE_UNLOAD_SECONDS"
            ),
            preload=_parse_bool(get("PRELOAD"), True),
            non_english=_parse_bool(get("NON_ENGLISH"), False),
            honor_client_language=_parse_bool(get("HONOR_CLIENT_LANGUAGE"), False),
            lang_confidence=_parse_float(get("LANG_CONFIDENCE"), 0.5, "WHUB_LANG_CONFIDENCE"),
            english_engine=(get("ENGLISH_ENGINE") or "whisper").strip().lower(),
            parakeet_model=(get("PARAKEET_MODEL") or "moondream/parakeet-ultra").strip(),
            max_audio_seconds=_parse_int(get("MAX_AUDIO_SECONDS"), 1800, "WHUB_MAX_AUDIO_SECONDS"),
            default_vocabulary=(get("DEFAULT_VOCABULARY") or "").strip(),
            typing_wpm=_parse_int(get("TYPING_WPM"), 40, "WHUB_TYPING_WPM"),
            trusted_proxies=(get("TRUSTED_PROXIES") or "127.0.0.1").strip(),
            cleanup_enabled=_parse_bool(get("CLEANUP_ENABLED"), False),
            cleanup_provider=(get("CLEANUP_PROVIDER") or "local").strip().lower(),
            cleanup_base_url=(get("CLEANUP_BASE_URL") or "").strip(),
            cleanup_model=(get("CLEANUP_MODEL") or "").strip(),
            cleanup_api_key=(get("CLEANUP_API_KEY") or "").strip(),
            cleanup_headers=(get("CLEANUP_HEADERS") or "").strip(),
            cleanup_timeout_seconds=_parse_float(
                get("CLEANUP_TIMEOUT_SECONDS"), 20.0, "WHUB_CLEANUP_TIMEOUT_SECONDS"
            ),
            cleanup_reasoning_effort=(get("CLEANUP_REASONING_EFFORT") or "off").strip().lower(),
            cleanup_prompt=(get("CLEANUP_PROMPT") or DEFAULT_CLEANUP_PROMPT),
            cleanup_profiles=(get("CLEANUP_PROFILES") or "").strip() or DEFAULT_CLEANUP_PROFILES,
            # Blank variables (``WHUB_MODEL=``) mean "unset", so they must not lock a setting.
            env_names=frozenset(
                key for key, value in merged.items() if key.startswith("WHUB_") and str(value).strip()
            ),
        )
