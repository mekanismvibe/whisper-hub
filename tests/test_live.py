from __future__ import annotations

import asyncio
import base64
import json
import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from whisper_hub import live
from whisper_hub.app import BULK, INTERACTIVE, InferenceLimiter

from .conftest import FakeEngine, auth, create_and_pair, make_result

FILE = ("a.wav", b"fake", "audio/wav")


def pcm(seconds: float, amplitude: float, rate: int = 16000) -> bytes:
    t = np.arange(int(seconds * rate)) / rate
    wave = amplitude * np.sin(2 * np.pi * 220 * t)
    return (wave * 32767).astype("<i2").tobytes()


@pytest.fixture(autouse=True)
def energy_vad(monkeypatch):
    # A sine tone is not speech to Silero; the energy detector is deterministic.
    monkeypatch.setattr(live, "speech_spans", live._energy_spans)


def receive_until(ws, kind: str, limit: int = 50) -> list[dict]:
    events = []
    for _ in range(limit):
        event = json.loads(ws.receive_text())
        events.append(event)
        if event["type"] == kind:
            return events
    raise AssertionError(f"no {kind} in {[e['type'] for e in events]}")


def test_live_session_commits_on_pause_and_stores_one_entry(admin: TestClient, fake: FakeEngine):
    device, key, _ = create_and_pair(admin, "Mac")
    # Greedy partials and the full-beam final decode return different text.
    fake.audio_handler = lambda audio, prompt, beam: make_result("Hello" if beam == 1 else "Hello there.")
    with admin.websocket_connect("/v1/realtime?sample_rate=16000", headers=auth(key)) as ws:
        created = json.loads(ws.receive_text())
        assert created["type"] == "transcription_session.created"
        assert created["session"]["whub_sample_rate"] == 16000
        ws.send_bytes(pcm(1.2, 0.3))
        ws.send_bytes(pcm(1.0, 0.0))
        events = receive_until(ws, "conversation.item.input_audio_transcription.completed")
        types = [event["type"] for event in events]
        assert "input_audio_buffer.committed" in types
        completed = events[-1]
        assert completed["transcript"] == "Hello there."
        delta = next(e for e in events if e["type"] == "conversation.item.input_audio_transcription.delta")
        assert delta["item_id"] == completed["item_id"]
        ws.send_text(json.dumps({"type": "whub.finish"}))
        done = receive_until(ws, "whub.session.done")[-1]
    assert done["text"] == "Hello there."
    assert done["transcription_id"]
    # The committed text comes from the configured-beam decode.
    assert fake.audio_calls[-1]["beam_size"] is None
    history = admin.get("/api/admin/transcriptions").json()["items"]
    assert len(history) == 1
    assert history[0]["endpoint"] == "live" and history[0]["device_id"] == device["id"]
    assert history[0]["audio_duration_s"] == pytest.approx(2.2, abs=0.05)


def test_live_accepts_openai_base64_audio_at_24khz(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    fake.audio_handler = lambda audio, prompt, beam: make_result("Base sixty four.")
    with admin.websocket_connect(
        "/v1/realtime", subprotocols=["realtime", f"openai-insecure-api-key.{key}"]
    ) as ws:
        assert json.loads(ws.receive_text())["session"]["whub_sample_rate"] == 24000
        audio = base64.b64encode(pcm(1.0, 0.3, rate=24000)).decode()
        ws.send_text(json.dumps({"type": "input_audio_buffer.append", "audio": audio}))
        ws.send_text(json.dumps({"type": "input_audio_buffer.commit"}))
        completed = receive_until(ws, "conversation.item.input_audio_transcription.completed")[-1]
        assert completed["transcript"] == "Base sixty four."
        ws.send_text(json.dumps({"type": "whub.finish"}))
        receive_until(ws, "whub.session.done")
    # 1 s at 24 kHz became 1 s at 16 kHz.
    assert fake.audio_calls[-1]["samples"] == pytest.approx(16000, abs=2)


def test_live_rejects_bad_keys_and_foreign_origins(admin: TestClient):
    with admin.websocket_connect("/v1/realtime", headers=auth("whk_nope")) as ws:
        event = json.loads(ws.receive_text())
        assert event["error"]["code"] == "invalid_api_key"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()
    # The dashboard cookie only works from the dashboard's own origin.
    with admin.websocket_connect("/v1/realtime", headers={"origin": "http://evil.example"}) as ws:
        assert json.loads(ws.receive_text())["error"]["code"] == "invalid_api_key"
    with admin.websocket_connect("/v1/realtime?sample_rate=16000", headers={"origin": "http://testserver"}) as ws:
        assert json.loads(ws.receive_text())["type"] == "transcription_session.created"
        ws.send_text(json.dumps({"type": "whub.finish"}))
        done = receive_until(ws, "whub.session.done")[-1]
        assert done["text"] == "" and done["transcription_id"] is None


def test_live_does_not_accept_keys_in_the_url(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    with admin.websocket_connect(f"/v1/realtime?sample_rate=16000&api_key={key}") as ws:
        assert json.loads(ws.receive_text())["error"]["code"] == "invalid_api_key"


def test_live_rejects_unsupported_sample_rate(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    with admin.websocket_connect("/v1/realtime?sample_rate=12345", headers=auth(key)) as ws:
        assert json.loads(ws.receive_text())["error"]["code"] == "invalid_sample_rate"


def test_resampler_is_continuous_across_chunks():
    source = np.sin(np.linspace(0, 40 * np.pi, 48000)).astype(np.float32)
    whole = live.Resampler(48000)(source)
    chunked = live.Resampler(48000)
    pieces = np.concatenate([chunked(source[i : i + 1234]) for i in range(0, len(source), 1234)])
    assert abs(len(whole) - 16000) <= 1
    assert len(pieces) == len(whole)
    assert np.allclose(pieces, whole, atol=1e-5)


# --------------------------------------------------------------------------- SSE


def test_stream_true_returns_server_sent_events(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    result = make_result("First part. Second part.")
    result.segments = [
        {"id": 0, "start": 0.0, "end": 1.0, "text": " First part."},
        {"id": 1, "start": 1.0, "end": 2.0, "text": " Second part."},
    ]
    fake.push(result)
    response = admin.post(
        "/v1/audio/transcriptions", headers=auth(key), files={"file": FILE}, data={"stream": "true"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert [e["type"] for e in events] == ["transcript.text.delta", "transcript.text.delta", "transcript.text.done"]
    assert events[0]["delta"] == "First part."
    assert events[1]["delta"] == " Second part."
    assert events[2]["text"] == "First part. Second part."
    assert events[2]["whub_transcription_id"]


def test_stream_reports_errors_as_events(admin: TestClient, fake: FakeEngine):
    from whisper_hub.errors import DecodeError

    _, key, _ = create_and_pair(admin)
    fake.push(DecodeError("bad"))
    response = admin.post(
        "/v1/audio/transcriptions", headers=auth(key), files={"file": FILE}, data={"stream": "true"}
    )
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert events[-1]["type"] == "error"
    assert events[-1]["error"]["code"] == "invalid_audio"


# --------------------------------------------------------------------------- lanes


def test_bulk_lane_does_not_block_dictation():
    async def scenario() -> list[str]:
        limiter = InferenceLimiter(1)
        order: list[str] = []
        release = asyncio.Event()

        async def long_job():
            async with limiter.slot(BULK):
                order.append("bulk-start")
                await release.wait()
                order.append("bulk-end")

        async def dictation():
            async with limiter.slot(INTERACTIVE):
                order.append("dictation")

        job = asyncio.create_task(long_job())
        await asyncio.sleep(0)
        await asyncio.wait_for(dictation(), timeout=1)
        release.set()
        await job
        return order

    assert asyncio.run(scenario()) == ["bulk-start", "dictation", "bulk-end"]


def test_long_uploads_use_the_bulk_lane(admin: TestClient, fake: FakeEngine, monkeypatch):
    from whisper_hub import app as app_module

    _, key, _ = create_and_pair(admin)
    lanes: list[str] = []
    original = InferenceLimiter.slot

    def spy(self, lane=INTERACTIVE):
        lanes.append(lane)
        return original(self, lane)

    monkeypatch.setattr(InferenceLimiter, "slot", spy)
    monkeypatch.setattr(app_module, "declared_duration", lambda data: 600.0 if data == b"long" else 5.0)
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": ("a.m4a", b"long", "audio/mp4")})
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": ("a.m4a", b"short", "audio/mp4")})
    assert lanes == [BULK, INTERACTIVE]


def test_multi_utterance_session_is_redecoded_as_a_whole(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    whole = 16000 * 3

    def handler(audio, prompt, beam):
        return make_result("One whole sentence." if len(audio) >= whole else "Part.")

    fake.audio_handler = handler
    with admin.websocket_connect("/v1/realtime?sample_rate=16000", headers=auth(key)) as ws:
        ws.receive_text()
        ws.send_bytes(pcm(0.8, 0.3) + pcm(1.0, 0.0))
        receive_until(ws, "conversation.item.input_audio_transcription.completed")
        ws.send_bytes(pcm(0.8, 0.3) + pcm(1.0, 0.0))
        receive_until(ws, "conversation.item.input_audio_transcription.completed")
        ws.send_text(json.dumps({"type": "whub.finish"}))
        done = receive_until(ws, "whub.session.done")[-1]
    assert done["text"] == "One whole sentence."
    assert admin.get("/api/admin/transcriptions").json()["items"][0]["text"] == "One whole sentence."


def test_forced_commit_with_nothing_left_still_completes(admin: TestClient, fake: FakeEngine):
    """Dictate pauses, then commits, and waits for a completed event before closing."""
    _, key, _ = create_and_pair(admin, "Pixel", "android")
    fake.audio_handler = lambda audio, prompt, beam: make_result("Hello there.")
    with admin.websocket_connect("/v1/realtime?intent=transcription", headers=auth(key)) as ws:
        json.loads(ws.receive_text())
        ws.send_bytes(pcm(1.2, 0.3, 24000))
        ws.send_bytes(pcm(1.0, 0.0, 24000))
        receive_until(ws, "conversation.item.input_audio_transcription.completed")
        fake.audio_handler = lambda audio, prompt, beam: make_result("")
        ws.send_text(json.dumps({"type": "input_audio_buffer.commit"}))
        completed = receive_until(ws, "conversation.item.input_audio_transcription.completed")[-1]
        assert completed["transcript"] == ""


def test_live_session_applies_request_options(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin, "Phone")
    fake.audio_handler = lambda audio, prompt, beam: make_result("Buy milk.")
    url = "/v1/realtime?sample_rate=16000&title=Groceries&tags=home&star=true"
    with admin.websocket_connect(url, headers=auth(key)) as ws:
        json.loads(ws.receive_text())
        ws.send_bytes(pcm(1.2, 0.3))
        ws.send_bytes(pcm(1.0, 0.0))
        receive_until(ws, "conversation.item.input_audio_transcription.completed")
        ws.send_text(json.dumps({"type": "whub.finish"}))
        done = receive_until(ws, "whub.session.done")[-1]
    entry = admin.get(f"/api/admin/transcriptions/{done['transcription_id']}").json()
    assert entry["title"] == "Groceries" and entry["tags"] == ["home"] and entry["starred"]


def test_live_session_save_false_and_bad_options(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin, "Phone")
    fake.audio_handler = lambda audio, prompt, beam: make_result("Secret.")
    with admin.websocket_connect("/v1/realtime?sample_rate=16000&save=false", headers=auth(key)) as ws:
        json.loads(ws.receive_text())
        ws.send_bytes(pcm(1.2, 0.3))
        ws.send_bytes(pcm(1.0, 0.0))
        receive_until(ws, "conversation.item.input_audio_transcription.completed")
        ws.send_text(json.dumps({"type": "whub.finish"}))
        done = receive_until(ws, "whub.session.done")[-1]
    assert done["text"] == "Secret." and done["transcription_id"] is None
    assert admin.get("/api/admin/transcriptions").json()["items"] == []
    with admin.websocket_connect("/v1/realtime?sample_rate=16000&star=maybe", headers=auth(key)) as ws:
        error = json.loads(ws.receive_text())
        assert error["type"] == "error" and error["error"]["code"] == "invalid_option"
