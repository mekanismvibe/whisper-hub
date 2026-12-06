"""Stability, transcript quality, stats and text-cleanup behaviour."""

from __future__ import annotations

import io
import json
import sqlite3
import wave
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from whisper_hub import auth as auth_module
from whisper_hub import cleanup as cleanup_module
from whisper_hub.auth import LoginLimiter
from whisper_hub.config import Config
from whisper_hub.db import SCHEMA, Database
from whisper_hub.engine import (
    TranscriptionResult,
    WhisperEngine,
    _decode_audio,
    _prompt_options,
    drop_hallucinated_segments,
)
from whisper_hub.errors import AudioTooLongError
from whisper_hub.manager import EngineManager
from whisper_hub.settings import SECRET_MASK, SettingsError, SettingsStore

from .conftest import FakeEngine, auth, create_and_pair, make_result

FILE = ("clip.wav", b"pretend-this-is-audio", "audio/wav")


def post_audio(client: TestClient, key: str, data: dict[str, str] | None = None):
    return client.post(
        "/v1/audio/transcriptions", headers=auth(key), files={"file": FILE}, data=data or {}
    )


def _wav_bytes(seconds: float, rate: int = 16000) -> bytes:
    frames = int(seconds * rate)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(np.zeros(frames, dtype=np.int16).tobytes())
    return buffer.getvalue()


# ------------------------------------------------------------------ audio length cap


def test_decode_rejects_audio_longer_than_the_cap():
    with pytest.raises(AudioTooLongError):
        _decode_audio(_wav_bytes(3.0), 1.0)


def test_decode_accepts_audio_within_the_cap():
    assert len(_decode_audio(_wav_bytes(1.0), 5.0)) == 16000


def test_decode_without_a_cap_is_unchanged():
    assert len(_decode_audio(_wav_bytes(1.0), None)) == 16000


def test_too_long_audio_is_a_413(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    engine: FakeEngine = admin.app.state.engine
    engine.push(AudioTooLongError(1800))
    response = post_audio(admin, key)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "audio_too_long"
    assert "30 minutes" in response.json()["error"]["message"]


# ------------------------------------------------------------------------- readiness


def test_readyz_is_503_until_a_model_is_loaded(client: TestClient):
    engine: FakeEngine = client.app.state.engine
    engine.models_loaded = False
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["ready"] is False

    engine.models_loaded = True
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["ready"] is True


def test_readyz_is_503_during_first_run_setup(client_factory):
    client, _, _ = client_factory(admin_password=None)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["setup_required"] is True


# --------------------------------------------------------------------- login limiter


def test_login_failures_decay(monkeypatch):
    clock = {"now": 1000.0}
    monkeypatch.setattr(auth_module.time, "monotonic", lambda: clock["now"])
    limiter = LoginLimiter(decay_seconds=900.0)

    for _ in range(5):
        limiter.record_failure("1.2.3.4")
    with pytest.raises(Exception) as excinfo:
        limiter.check("1.2.3.4")
    assert getattr(excinfo.value, "status_code", None) == 429

    # The lockout expires and, after the decay window (counted from the end of the
    # lockout), the counter starts again: five fresh failures are needed before the
    # next lockout instead of one.
    clock["now"] += 30.0 + 900.0 + 1
    limiter.check("1.2.3.4")
    for _ in range(4):
        limiter.record_failure("1.2.3.4")
    limiter.check("1.2.3.4")


def test_login_limiter_is_per_address(monkeypatch):
    clock = {"now": 500.0}
    monkeypatch.setattr(auth_module.time, "monotonic", lambda: clock["now"])
    limiter = LoginLimiter()
    for _ in range(6):
        limiter.record_failure("10.0.0.1")
    with pytest.raises(Exception):
        limiter.check("10.0.0.1")
    limiter.check("10.0.0.2")  # a different device is not locked out


# ------------------------------------------------------------------- idle unload race


class _IdleModels:
    def __init__(self) -> None:
        self.models_loaded = True
        self.idle_seconds = 100.0
        self.unloads = 0

    def get_model(self, *, translate: bool):  # pragma: no cover - not used here
        raise AssertionError("no inference expected")

    def touch(self) -> None:
        pass

    def unload(self) -> bool:
        self.unloads += 1
        self.models_loaded = False
        return True


def _engine_with(models: _IdleModels) -> WhisperEngine:
    engine = WhisperEngine(Config(model="fake"), models=models)
    engine.speech = None
    return engine


def test_idle_unload_waits_for_in_flight_requests():
    models = _IdleModels()
    engine = _engine_with(models)
    engine._inflight = 1  # a request is decoding right now
    assert engine.unload_if_idle(10.0) is False
    assert models.unloads == 0
    assert models.models_loaded is True

    engine._inflight = 0
    assert engine.unload_if_idle(10.0) is True
    assert models.unloads == 1


def test_idle_unload_respects_the_timeout_and_retired_engines():
    models = _IdleModels()
    engine = _engine_with(models)
    models.idle_seconds = 1.0
    assert engine.unload_if_idle(10.0) is False

    models.idle_seconds = 100.0
    engine.retire()
    assert engine.unload_if_idle(10.0) is False


# --------------------------------------------------------------------- failed swaps


class _SwapEngine:
    def __init__(self, *, fail: bool) -> None:
        self.fail = fail
        self.unloaded = 0
        self.models_loaded = False

    def load(self) -> None:
        if self.fail:
            raise RuntimeError("out of memory")

    def unload(self) -> bool:
        self.unloaded += 1
        self.models_loaded = False
        return True

    def retire(self) -> None:
        self.unload()

    @property
    def model_name(self) -> str:
        return "swap"


def test_failed_swap_releases_the_half_loaded_engine():
    previous = _SwapEngine(fail=False)
    previous.models_loaded = True
    manager = EngineManager(previous)
    replacement = _SwapEngine(fail=True)
    assert manager.request_swap(lambda: replacement, model="swap") is True
    assert manager.wait(5.0) is True
    assert replacement.unloaded == 1
    assert manager.status()["state"] == "error"
    assert previous.models_loaded is True  # the old engine keeps serving


# ---------------------------------------------------------------------- migrations


def test_fresh_database_is_migrated_to_the_current_version(tmp_path: Path):
    db = Database(tmp_path / "fresh.db")
    db.initialize()
    with sqlite3.connect(tmp_path / "fresh.db") as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        devices = {row[1] for row in conn.execute("PRAGMA table_info(devices)")}
        rows = {row[1] for row in conn.execute("PRAGMA table_info(transcriptions)")}
    assert version == 4
    assert "vocabulary" in devices
    assert {"raw_text", "cleanup_status", "cleanup_model", "cleanup_ms"} <= rows
    assert {"title", "starred", "edited_at"} <= rows


def test_an_older_database_is_migrated_in_place(tmp_path: Path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)  # the schema as it was before versioning existed
        conn.execute(
            "INSERT INTO devices (name, kind, status, builtin, created_at) "
            "VALUES ('Phone', 'iphone', 'active', 0, '2026-01-01T00:00:00.000000Z')"
        )
        conn.execute(
            "INSERT INTO transcriptions (device_id, created_at, text, task) "
            "VALUES (1, '2026-01-01T00:00:01.000000Z', 'hello', 'transcribe')"
        )
    db = Database(path)
    db.initialize()
    assert db.get_device(1)["vocabulary"] == ""
    assert db.get_transcription(1)["raw_text"] is None
    assert db.stats()["transcriptions_total"] == 1
    # Running again is a no-op.
    db.initialize()
    assert db.stats()["transcriptions_total"] == 1


# --------------------------------------------------------------- hallucination filter


def _result(*segments: dict[str, Any]) -> TranscriptionResult:
    text = "".join(segment["text"] for segment in segments).strip()
    return TranscriptionResult(
        text=text,
        detected_language="en",
        language_probability=0.9,
        task="transcribe",
        duration_s=3.0,
        segments=list(segments),
        model="fake",
    )


def test_noise_induced_segments_are_dropped():
    result = _result(
        {"text": " Thank you.", "no_speech_prob": 0.92, "avg_logprob": -0.2},
        {"text": " The meeting is at three.", "no_speech_prob": 0.02, "avg_logprob": -0.2},
    )
    assert drop_hallucinated_segments(result) == 1
    assert result.text == "The meeting is at three."
    assert len(result.segments) == 1


def test_real_speech_is_never_dropped():
    result = _result(
        {"text": " Thank you.", "no_speech_prob": 0.05, "avg_logprob": -0.2},
        {"text": " Okay.", "no_speech_prob": 0.9, "avg_logprob": -0.3},
        {"text": " ...", "no_speech_prob": 0.3, "avg_logprob": -0.3},
    )
    assert drop_hallucinated_segments(result) == 0
    assert result.text == "Thank you. Okay. ..."


def test_segments_without_probabilities_are_kept():
    result = _result({"text": " Thank you."})
    assert drop_hallucinated_segments(result) == 0


# ------------------------------------------------------------------------ vocabulary


def test_prompt_options_merge_prompt_and_vocabulary():
    assert _prompt_options(None, None) == {"initial_prompt": None, "hotwords": None}
    assert _prompt_options("Names: Alice", None) == {
        "initial_prompt": "Names: Alice",
        "hotwords": None,
    }
    assert _prompt_options(None, "Kubernetes") == {
        "initial_prompt": None,
        "hotwords": "Kubernetes",
    }
    # faster-whisper ignores hotwords when a prompt is set, so both go into the prompt.
    assert _prompt_options("Names: Alice", "Kubernetes") == {
        "initial_prompt": "Names: Alice Kubernetes",
        "hotwords": None,
    }


def test_device_vocabulary_reaches_the_engine(admin: TestClient):
    device, key, _ = create_and_pair(admin)
    engine: FakeEngine = admin.app.state.engine
    response = admin.patch(
        f"/api/admin/devices/{device['id']}", json={"vocabulary": "  Kubernetes   Proxmox "}
    )
    assert response.status_code == 200
    assert response.json()["device"]["vocabulary"] == "Kubernetes Proxmox"

    assert post_audio(admin, key).status_code == 200
    assert engine.calls[-1]["vocabulary"] == "Kubernetes Proxmox"


def test_default_vocabulary_applies_to_devices_without_one(client_factory):
    client, engine, _ = client_factory(default_vocabulary="Homelab, Proxmox")
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    assert engine.calls[-1]["vocabulary"] == "Homelab, Proxmox"


def test_vocabulary_is_validated(admin: TestClient):
    device, _, _ = create_and_pair(admin)
    response = admin.patch(f"/api/admin/devices/{device['id']}", json={"vocabulary": "x" * 1001})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_vocabulary"


# --------------------------------------------------------------------- key rotation


def test_rotating_a_key_invalidates_the_old_one(admin: TestClient):
    device, old_key, code = create_and_pair(admin)
    response = admin.post(f"/api/admin/devices/{device['id']}/rotate")
    assert response.status_code == 200, response.text
    new_key = response.json()["api_key"]
    assert new_key.startswith("whk_") and new_key != old_key
    assert response.json()["device"]["status"] == "active"

    assert post_audio(admin, old_key).status_code == 401
    assert post_audio(admin, new_key).status_code == 200
    # The pairing link that was still open cannot replace the rotated key.
    assert admin.post(f"/pair/{code}?format=json").status_code in (404, 410)


def test_builtin_device_has_no_key_to_rotate(admin: TestClient):
    web = next(d for d in admin.get("/api/admin/devices").json()["devices"] if d["builtin"])
    assert admin.post(f"/api/admin/devices/{web['id']}/rotate").status_code == 400


def test_pairing_state_is_reported_without_the_code(admin: TestClient):
    device, key, code = create_and_pair(admin)
    state = admin.get(f"/api/admin/devices/{device['id']}/pairing").json()["pairing"]
    assert state["claimed"] is True
    assert state["expired"] is False
    assert code not in json.dumps(state)

    fresh = admin.post("/api/admin/devices", json={"name": "Unclaimed", "kind": "linux"}).json()
    state = admin.get(f"/api/admin/devices/{fresh['device']['id']}/pairing").json()["pairing"]
    assert state["claimed"] is False
    assert state["expired"] is False

    # Rotating the key invalidates the open code, which is reported as gone.
    admin.post(f"/api/admin/devices/{fresh['device']['id']}/rotate")
    assert admin.get(f"/api/admin/devices/{fresh['device']['id']}/pairing").json()["pairing"] is None


# ---------------------------------------------------------------------------- stats


def test_stats_report_audio_words_and_latency(admin: TestClient):
    db: Database = admin.app.state.db
    device_id = admin.app.state.web_device_id
    for index, (duration, ms) in enumerate([(10.0, 100), (20.0, 200), (30.0, 300)]):
        db.insert_transcription(
            device_id=device_id,
            text="one two three",
            detected_language="en",
            language_probability=0.9,
            task="transcribe",
            audio_duration_s=duration,
            processing_ms=ms,
            model="fake",
            endpoint="web",
            client_user_agent=None,
        )
    admin.app.state.stats_cache.update({"at": 0.0, "value": None})
    stats = admin.get("/api/admin/stats").json()
    assert stats["transcriptions_total"] == 3
    assert stats["audio_seconds_total"] == 60.0
    assert stats["words_total"] == 9
    assert stats["latency_p50_ms"] == 200
    assert stats["latency_p95_ms"] == 300
    assert stats["latency_samples"] == 3
    web = next(d for d in stats["per_device"] if d["kind"] == "web")
    assert web["audio_seconds"] == 60.0


def test_stats_are_cached_between_polls(admin: TestClient):
    first = admin.get("/api/admin/stats").json()
    admin.app.state.db.clear_transcriptions()
    assert admin.get("/api/admin/stats").json()["transcriptions_total"] == first[
        "transcriptions_total"
    ]


def test_max_audio_seconds_reaches_the_running_engine(admin: TestClient):
    engine: FakeEngine = admin.app.state.engine
    engine.config = admin.app.state.config  # type: ignore[attr-defined]
    response = admin.post("/api/admin/settings", json={"max_audio_seconds": 90})
    assert response.status_code == 200, response.text
    assert response.json()["values"]["max_audio_seconds"] == 90
    assert engine.config.max_audio_seconds == 90  # type: ignore[attr-defined]


# -------------------------------------------------------------------- text cleanup


class _StubResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("POST", "http://stub/chat/completions"),
                response=httpx.Response(self.status_code),
            )

    def json(self) -> Any:
        return self._payload


class _StubClient:
    """Records the request the cleaner makes and replies with a canned response."""

    calls: list[dict[str, Any]] = []
    response: Any = None
    responses: list[Any] = []
    error: BaseException | None = None

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def __aenter__(self) -> "_StubClient":
        return self

    async def __aexit__(self, *args: Any) -> bool:
        return False

    async def post(self, url: str, *, headers: dict[str, str], json: dict[str, Any]):
        type(self).calls.append({"url": url, "headers": headers, "json": json, "client": self})
        if type(self).error is not None:
            raise type(self).error
        if type(self).responses:
            return type(self).responses.pop(0)
        return type(self).response


@pytest.fixture
def stub_http(monkeypatch):
    _StubClient.calls = []
    _StubClient.error = None
    _StubClient.responses = []
    _StubClient.response = _StubResponse(
        {"choices": [{"message": {"content": "The meeting is at three."}}]}
    )
    monkeypatch.setattr(cleanup_module.httpx, "AsyncClient", _StubClient)
    return _StubClient


def test_cleanup_is_off_by_default(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    response = post_audio(admin, key)
    assert response.json()["text"] == "Hello world."
    assert "X-Whub-Cleanup" not in response.headers
    assert admin.get("/api/admin/settings").json()["values"]["cleanup_enabled"] is False


def test_cleanup_applies_and_keeps_the_original(client_factory, stub_http):
    client, _, _ = client_factory(
        cleanup_enabled=True,
        cleanup_model="llama3.2",
        cleanup_base_url="http://127.0.0.1:11434/v1",
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    response = post_audio(client, key)
    assert response.status_code == 200, response.text
    assert response.json()["text"] == "The meeting is at three."
    assert response.headers["X-Whub-Cleanup"] == "applied"

    call = stub_http.calls[-1]
    assert call["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert call["json"]["model"] == "llama3.2"
    assert call["json"]["messages"][0]["role"] == "system"
    assert call["json"]["messages"][1] == {"role": "user", "content": "Hello world."}
    assert "Authorization" not in call["headers"]

    row = client.get("/api/admin/transcriptions").json()["items"][0]
    assert row["text"] == "The meeting is at three."
    assert row["raw_text"] == "Hello world."
    assert row["cleanup_status"] == "applied"
    assert row["cleanup_model"] == "llama3.2"


def test_cleanup_sends_the_key_and_custom_headers(client_factory, stub_http):
    client, _, _ = client_factory(
        cleanup_enabled=True,
        cleanup_provider="api",
        cleanup_model="gpt-4o-mini",
        cleanup_base_url="https://api.example.com/v1/",
        cleanup_api_key="sk-secret",
        cleanup_headers=json.dumps(
            [{"name": "X-Title", "value": "whisper-hub"}, {"name": "Authorization", "value": "Bearer other"}]
        ),
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    headers = stub_http.calls[-1]["headers"]
    assert stub_http.calls[-1]["url"] == "https://api.example.com/v1/chat/completions"
    assert headers["X-Title"] == "whisper-hub"
    assert headers["Authorization"] == "Bearer other"  # a custom header wins


def test_cleanup_failure_returns_the_raw_transcript(client_factory, stub_http):
    stub_http.error = RuntimeError("connection refused")
    client, _, _ = client_factory(cleanup_enabled=True, cleanup_model="llama3.2")
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    response = post_audio(client, key)
    assert response.status_code == 200
    assert response.json()["text"] == "Hello world."
    assert response.headers["X-Whub-Cleanup"] == "failed"
    row = client.get("/api/admin/transcriptions").json()["items"][0]
    assert row["raw_text"] == "Hello world."
    assert row["cleanup_status"] == "failed"


def test_cleanup_skips_empty_transcripts(client_factory, stub_http):
    client, engine, _ = client_factory(cleanup_enabled=True, cleanup_model="llama3.2")
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    engine.push(make_result("   "))
    response = post_audio(client, key)
    assert response.status_code == 200
    assert stub_http.calls == []


def test_cleanup_test_endpoint_uses_unsaved_values(client_factory, stub_http):
    client, _, _ = client_factory()
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    response = client.post(
        "/api/admin/cleanup/test",
        json={
            "text": "um so like the meeting is at three",
            "cleanup_model": "qwen2.5:3b",
            "cleanup_base_url": "http://ollama.example.com/v1",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "applied"
    assert response.json()["endpoint"] == "http://ollama.example.com/v1/chat/completions"
    assert stub_http.calls[-1]["json"]["model"] == "qwen2.5:3b"
    # Testing does not switch the feature on.
    assert client.get("/api/admin/settings").json()["values"]["cleanup_enabled"] is False


def test_cleanup_secrets_are_masked_and_preserved(client_factory, stub_http):
    client, _, _ = client_factory(
        cleanup_enabled=True,
        cleanup_model="gpt-4o-mini",
        cleanup_api_key="sk-secret",
        cleanup_headers=json.dumps(
            [{"name": "X-Api-Key", "value": "header-secret"}, {"name": "X-Title", "value": "hub"}]
        ),
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    values = client.get("/api/admin/settings").json()["values"]
    assert values["cleanup_api_key"] == SECRET_MASK
    headers = {header["name"]: header for header in values["cleanup_headers"]}
    assert headers["X-Api-Key"] == {"name": "X-Api-Key", "value": SECRET_MASK, "secret": True}
    assert headers["X-Title"] == {"name": "X-Title", "value": "hub", "secret": False}

    # Re-posting the mask (as the dashboard does on save) keeps the stored secrets.
    response = client.post(
        "/api/admin/settings",
        json={
            "cleanup_enabled": True,
            "cleanup_model": "gpt-4o-mini",
            "cleanup_api_key": SECRET_MASK,
            "cleanup_headers": values["cleanup_headers"],
        },
    )
    assert response.status_code == 200, response.text
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    sent = stub_http.calls[-1]["headers"]
    assert sent["Authorization"] == "Bearer sk-secret"
    assert sent["X-Api-Key"] == "header-secret"


def test_cleanup_settings_are_validated(tmp_path: Path):
    store = SettingsStore(
        Config(model="small", data_dir=tmp_path), _initialized_db(tmp_path)
    )
    with pytest.raises(SettingsError):
        store.update({"cleanup_enabled": True, "cleanup_model": ""})
    with pytest.raises(SettingsError):
        store.update({"cleanup_timeout_seconds": 0})
    with pytest.raises(SettingsError):
        store.update({"cleanup_base_url": "not-a-url"})
    with pytest.raises(SettingsError):
        store.update({"cleanup_headers": json.dumps([{"name": "Bad Header", "value": "x"}])})
    with pytest.raises(SettingsError):
        store.update({"cleanup_headers": json.dumps([{"name": "X", "value": "a\r\nb"}])})
    with pytest.raises(SettingsError):
        store.update({"max_audio_seconds": -1})
    store.update(
        {
            "cleanup_enabled": True,
            "cleanup_model": "llama3.2",
            "cleanup_headers": [{"name": "X-Title", "value": "hub"}],
            "max_audio_seconds": 600,
        }
    )
    config = store.effective_config()
    assert config.cleanup_enabled is True
    assert json.loads(config.cleanup_headers) == [{"name": "X-Title", "value": "hub"}]
    assert config.max_audio_seconds == 600


def _initialized_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "settings.db")
    db.initialize()
    return db


def test_cleanup_env_variables_are_read():
    config = Config.from_env(
        {
            "WHUB_MODEL": "small",
            "WHUB_CLEANUP_ENABLED": "true",
            "WHUB_CLEANUP_PROVIDER": "api",
            "WHUB_CLEANUP_MODEL": "gpt-4o-mini",
            "WHUB_MAX_AUDIO_SECONDS": "900",
            "WHUB_TRUSTED_PROXIES": "10.0.0.5",
        }
    )
    assert config.cleanup_enabled is True
    assert config.cleanup_provider == "api"
    assert config.cleanup_model == "gpt-4o-mini"
    assert config.max_audio_seconds == 900
    assert config.trusted_proxies == "10.0.0.5"
    assert "WHUB_CLEANUP_MODEL" in config.env_names


# ------------------------------------------------------------------ cleanup: thinking level


def test_cleanup_asks_for_no_thinking_by_default(client_factory, stub_http):
    # Reasoning models think unless told not to, so "off" is sent explicitly.
    client, _, _ = client_factory(cleanup_enabled=True, cleanup_model="llama3.2")
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    assert stub_http.calls[-1]["json"]["reasoning_effort"] == "none"
    assert stub_http.calls[-1]["json"]["stream"] is False


def test_cleanup_model_default_sends_no_reasoning_field(client_factory, stub_http):
    client, _, _ = client_factory(
        cleanup_enabled=True, cleanup_model="llama3.2", cleanup_reasoning_effort="default"
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    assert "reasoning_effort" not in stub_http.calls[-1]["json"]
    tested = client.post("/api/admin/cleanup/test", json={"text": "um hi"}).json()
    assert tested["reasoning"] == "default"


def test_cleanup_sends_the_chosen_reasoning_effort(client_factory, stub_http):
    client, _, _ = client_factory(
        cleanup_enabled=True, cleanup_model="gpt-5-mini", cleanup_reasoning_effort="high"
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    assert post_audio(client, key).status_code == 200
    assert stub_http.calls[-1]["json"]["reasoning_effort"] == "high"


def test_cleanup_retries_without_reasoning_when_the_endpoint_rejects_it(client_factory, stub_http):
    stub_http.responses = [
        _StubResponse({"error": {"message": "unknown field"}}, status_code=400),
        _StubResponse({"choices": [{"message": {"content": "The meeting is at three."}}]}),
    ]
    client, _, _ = client_factory(
        cleanup_enabled=True, cleanup_model="llama3.2", cleanup_reasoning_effort="medium"
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    response = post_audio(client, key)
    assert response.json()["text"] == "The meeting is at three."
    assert response.headers["X-Whub-Cleanup"] == "applied"
    assert len(stub_http.calls) == 2
    assert stub_http.calls[0]["json"]["reasoning_effort"] == "medium"
    assert "reasoning_effort" not in stub_http.calls[1]["json"]

    # The rejection is remembered: the next dictation goes out without the field
    # straight away instead of paying for another failed round trip.
    assert post_audio(client, key).headers["X-Whub-Cleanup"] == "applied"
    assert len(stub_http.calls) == 3
    assert "reasoning_effort" not in stub_http.calls[2]["json"]

    # The settings test button reports the same thing.
    stub_http.responses = [
        _StubResponse({"error": {"message": "unknown field"}}, status_code=400),
        _StubResponse({"choices": [{"message": {"content": "The meeting is at three."}}]}),
    ]
    tested = client.post(
        "/api/admin/cleanup/test", json={"text": "um the meeting is at three"}
    ).json()
    assert tested["status"] == "applied"
    assert tested["reasoning"] == "unsupported"


def test_cleanup_does_not_retry_other_errors(client_factory, stub_http):
    stub_http.response = _StubResponse({"error": "nope"}, status_code=401)
    client, _, _ = client_factory(
        cleanup_enabled=True, cleanup_model="llama3.2", cleanup_reasoning_effort="low"
    )
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    _, key, _ = create_and_pair(client)
    response = post_audio(client, key)
    assert response.headers["X-Whub-Cleanup"] == "failed"
    assert len(stub_http.calls) == 1


def test_cleanup_test_endpoint_reports_the_reasoning_status(client_factory, stub_http):
    client, _, _ = client_factory()
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    result = client.post(
        "/api/admin/cleanup/test",
        json={"text": "um so like the meeting is at three", "cleanup_model": "qwen3:8b", "cleanup_reasoning_effort": "high"},
    ).json()
    assert result["status"] == "applied"
    assert result["reasoning"] == "sent"
    assert stub_http.calls[-1]["json"]["reasoning_effort"] == "high"
    # An unsaved value is not stored.
    assert client.get("/api/admin/settings").json()["values"]["cleanup_reasoning_effort"] == "off"


def test_reasoning_effort_is_validated_and_persisted(client_factory):
    client, _, config = client_factory()
    client.post("/api/login", json={"password": "correct-horse-battery-staple"})
    bad = client.post("/api/admin/settings", json={"cleanup_reasoning_effort": "extreme"})
    assert bad.status_code == 400
    assert "Thinking must be one of" in bad.json()["error"]["message"]
    saved = client.post("/api/admin/settings", json={"cleanup_reasoning_effort": "LOW"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["values"]["cleanup_reasoning_effort"] == "low"
    assert client.get("/api/admin/settings").json()["values"]["cleanup_reasoning_effort"] == "low"


def test_reasoning_effort_env_variable():
    config = Config.from_env({"WHUB_CLEANUP_REASONING_EFFORT": "Medium"})
    assert config.cleanup_reasoning_effort == "medium"
    assert "WHUB_CLEANUP_REASONING_EFFORT" in config.env_names
    with pytest.raises(ValueError):
        Config(cleanup_reasoning_effort="extreme")
