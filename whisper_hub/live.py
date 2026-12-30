"""Live transcription over a WebSocket: text appears while you speak.

Whisper and Parakeet are not streaming models, so the hub streams the classic way: it
keeps the audio of the current utterance in memory, re-decodes it greedily every
fraction of a second for an interim ("partial") text, and once the speaker pauses (Silero
VAD) it decodes the utterance once more with the full beam and commits it. Committed
text never changes; only the partial does.

The protocol follows the event names of OpenAI's Realtime transcription API so existing
clients can talk to it, plus a few ``whub.*`` events:

client → server
  binary frame                         raw PCM16 little-endian mono at the session rate
  input_audio_buffer.append {audio}    base64 PCM16 (OpenAI style)
  input_audio_buffer.commit            end the current utterance now
  input_audio_buffer.clear             drop the uncommitted audio
  transcription_session.update         {session: {input_audio_transcription: {prompt}}}
  whub.finish                          finish: commit, store one history entry, close

server → client
  transcription_session.created / .updated
  whub.partial {item_id, text}                       interim text for the open utterance
  input_audio_buffer.committed {item_id, previous_item_id}
  conversation.item.input_audio_transcription.delta {item_id, delta}
  conversation.item.input_audio_transcription.completed {item_id, transcript}
  whub.session.done {text, raw_text, transcription_id, cleanup, duration}
  error {error: {type, code, message}}

Query parameters: ``sample_rate`` plus the upload endpoints' options (``cleanup``,
``cleanup_profile``, ``title``, ``tags``, ``star``, ``save``), applied to the stored note.

Audio is never stored. The whole session becomes one history entry when it ends; sessions
up to five minutes are re-decoded as a whole for that entry (still in memory only).
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import secrets
import time
from typing import Any
from urllib.parse import urlparse

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .auth import hash_device_key
from .engine import TranscriptionResult
from .errors import ApiError

logger = logging.getLogger(__name__)

RATE = 16000
DEFAULT_INPUT_RATE = 24000  # OpenAI's pcm16 default; the dashboard asks for 16000
ALLOWED_RATES = (8000, 16000, 22050, 24000, 32000, 44100, 48000, 96000)
PARTIAL_INTERVAL = 0.6  # seconds between interim decodes
MIN_PARTIAL_AUDIO = 0.5  # don't decode less than this
COMMIT_SILENCE = 0.9  # trailing silence that ends an utterance
# Sessions up to this long are decoded once more as a whole when they end, so the saved
# note has the accuracy of a normal upload instead of utterance seams. Memory only.
FINAL_PASS_MAX_SECONDS = 300.0
MAX_UTTERANCE = 24.0  # force a commit before Whisper's 30 s window
TICK = 0.15
MAX_SESSIONS = 4
IDLE_TIMEOUT = 600.0
MAX_FRAME_BYTES = 1024 * 1024
PROMPT_CONTEXT_CHARS = 200


class LiveError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class Resampler:
    """Streaming linear-interpolation resampler to 16 kHz (continuous across chunks)."""

    def __init__(self, source_rate: int) -> None:
        self.ratio = source_rate / RATE
        self._carry = np.zeros(0, dtype=np.float32)
        self._phase = 0.0

    def __call__(self, samples: np.ndarray) -> np.ndarray:
        if self.ratio == 1.0:
            return samples
        x = np.concatenate([self._carry, samples]) if self._carry.size else samples
        available = len(x) - 1 - self._phase
        if available < 0:
            self._carry = x
            return np.zeros(0, dtype=np.float32)
        count = int(np.floor(available / self.ratio)) + 1
        positions = self._phase + np.arange(count) * self.ratio
        out = np.interp(positions, np.arange(len(x)), x).astype(np.float32)
        next_position = positions[-1] + self.ratio
        keep_from = min(int(np.floor(next_position)), len(x))
        self._carry = x[keep_from:]
        self._phase = next_position - keep_from
        return out


def speech_spans(audio: np.ndarray) -> list[tuple[float, float]]:
    """Speech regions in seconds, from Silero VAD (shipped with faster-whisper)."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        spans = get_speech_timestamps(
            audio, VadOptions(min_silence_duration_ms=int(COMMIT_SILENCE * 1000) - 100, speech_pad_ms=120)
        )
        return [(span["start"] / RATE, span["end"] / RATE) for span in spans]
    except Exception:  # pragma: no cover - VAD unavailable: fall back to energy
        return _energy_spans(audio)


def _energy_spans(audio: np.ndarray, frame: float = 0.03, threshold: float = 0.01) -> list[tuple[float, float]]:
    size = int(RATE * frame)
    if audio.size < size:
        return []
    frames = audio[: audio.size - audio.size % size].reshape(-1, size)
    loud = np.sqrt((frames**2).mean(axis=1)) > threshold
    spans: list[tuple[float, float]] = []
    start = None
    for index, on in enumerate(loud):
        if on and start is None:
            start = index
        elif not on and start is not None:
            spans.append((start * frame, index * frame))
            start = None
    if start is not None:
        spans.append((start * frame, len(loud) * frame))
    return spans


class LiveSession:
    def __init__(
        self,
        app: FastAPI,
        websocket: WebSocket,
        device: dict[str, Any],
        rate: int,
        options: Any = None,
    ) -> None:
        self.app = app
        self.options = options
        self.ws = websocket
        self.device = device
        self.resampler = Resampler(rate)
        self.rate = rate
        self.buffer = np.zeros(0, dtype=np.float32)
        self.buffer_start = 0.0  # session time (s) of buffer[0]
        self.total_seconds = 0.0
        self.committed: list[dict[str, Any]] = []
        self.prompt: str | None = None
        self.item_id = self._new_item()
        self.previous_item: str | None = None
        self.dirty = False  # audio arrived since the last partial
        self.last_partial = 0.0
        self.last_partial_text = ""
        self.decode_ms = 0
        self.model = ""
        self.language = "en"
        self.last_audio = time.monotonic()
        self.finishing = False
        self.force_commit = False
        self.limit = float(app.state.config.max_audio_seconds or 0)
        self.session_audio: list[np.ndarray] | None = []
        self._send_lock = asyncio.Lock()

    @staticmethod
    def _new_item() -> str:
        return "item_" + secrets.token_hex(8)

    # ------------------------------------------------------------------ io

    async def send(self, payload: dict[str, Any]) -> None:
        payload.setdefault("event_id", "event_" + secrets.token_hex(6))
        async with self._send_lock:
            try:
                await self.ws.send_text(json.dumps(payload, ensure_ascii=False))
            except Exception:
                # The client is gone; the session still finishes and stores its text.
                pass

    async def error(self, code: str, message: str) -> None:
        await self.send({"type": "error", "error": {"type": "invalid_request_error", "code": code, "message": message}})

    def add_pcm16(self, data: bytes) -> None:
        if len(data) % 2:
            data = data[:-1]
        if not data:
            return
        samples = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
        resampled = self.resampler(samples)
        self.buffer = np.concatenate([self.buffer, resampled]) if self.buffer.size else resampled
        self.total_seconds += resampled.size / RATE
        if self.session_audio is not None:
            if self.total_seconds <= FINAL_PASS_MAX_SECONDS:
                self.session_audio.append(resampled)
            else:
                self.session_audio = None
        self.dirty = True
        self.last_audio = time.monotonic()

    async def handle_text(self, raw: str) -> None:
        try:
            event = json.loads(raw)
        except json.JSONDecodeError:
            await self.error("invalid_json", "Events must be JSON objects.")
            return
        if not isinstance(event, dict):
            await self.error("invalid_json", "Events must be JSON objects.")
            return
        kind = event.get("type")
        if kind == "input_audio_buffer.append":
            try:
                self.add_pcm16(base64.b64decode(str(event.get("audio") or ""), validate=True))
            except (binascii.Error, ValueError):
                await self.error("invalid_audio", "audio must be base64-encoded PCM16.")
        elif kind == "input_audio_buffer.commit":
            self.force_commit = True
        elif kind == "input_audio_buffer.clear":
            self.buffer = np.zeros(0, dtype=np.float32)
            self.buffer_start = self.total_seconds
            self.last_partial_text = ""
            self.session_audio = None  # the whole-session pass would bring it back
            await self.send({"type": "input_audio_buffer.cleared"})
        elif kind in ("transcription_session.update", "session.update"):
            session = event.get("session") if isinstance(event.get("session"), dict) else {}
            settings = session.get("input_audio_transcription")
            if isinstance(settings, dict) and isinstance(settings.get("prompt"), str):
                self.prompt = settings["prompt"].strip()[:1000] or None
            await self.send({"type": "transcription_session.updated", "session": self.describe()})
        elif kind in ("whub.finish", "session.close"):
            self.finishing = True
        else:
            await self.error("unknown_event", f"Unknown event type: {kind!r}.")

    def describe(self) -> dict[str, Any]:
        return {
            "object": "realtime.transcription_session",
            "input_audio_format": "pcm16",
            "whub_sample_rate": self.rate,
            "input_audio_transcription": {"model": "whisper-1", "prompt": self.prompt or ""},
            "turn_detection": {"type": "server_vad", "silence_duration_ms": int(COMMIT_SILENCE * 1000)},
        }

    # ------------------------------------------------------------------ decoding

    def _context(self) -> str | None:
        """The device vocabulary plus the tail of what was already said."""
        tail = " ".join(item["text"] for item in self.committed)[-PROMPT_CONTEXT_CHARS:]
        parts = [part for part in (self.prompt, tail.strip()) if part]
        return " ".join(parts) or None

    async def _decode(self, audio: np.ndarray, *, final: bool) -> TranscriptionResult | None:
        from .app import INTERACTIVE

        if audio.size < int(RATE * 0.2):
            return None
        started = time.perf_counter()
        async with self.app.state.limiter.slot(INTERACTIVE):
            result = await asyncio.to_thread(
                self.app.state.engine.transcribe_audio,
                audio,
                prompt=self._context(),
                vocabulary=self.vocabulary,
                beam_size=None if final else 1,
                without_timestamps=True,
            )
        self.app.state.dictionary.apply_result(result)
        self.decode_ms += int((time.perf_counter() - started) * 1000)
        self.model = result.model or self.model
        self.language = result.detected_language or self.language
        return result

    async def _final_pass(self) -> str | None:
        from .app import INTERACTIVE

        audio = np.concatenate(self.session_audio or [])
        self.session_audio = None
        started = time.perf_counter()
        try:
            async with self.app.state.limiter.slot(INTERACTIVE):
                result = await asyncio.to_thread(
                    self.app.state.engine.transcribe_audio,
                    audio,
                    prompt=self.prompt,
                    vocabulary=self.vocabulary,
                    without_timestamps=True,
                )
        except Exception as exc:
            logger.warning("live final pass failed (%s); keeping the live text", type(exc).__name__)
            return None
        finally:
            del audio
        self.decode_ms += int((time.perf_counter() - started) * 1000)
        return (result.text or "").strip() or None

    @property
    def vocabulary(self) -> str | None:
        vocabulary = (self.device.get("vocabulary") or "").strip()
        return self.app.state.dictionary.hints(vocabulary or self.app.state.config.default_vocabulary)

    async def commit(self, cut: float | None = None, *, forced: bool = False) -> None:
        """Finalize the open utterance up to ``cut`` seconds into the buffer (all if None).

        ``forced`` marks a client's ``input_audio_buffer.commit``. Clients such as the
        Dictate keyboard wait for a ``completed`` event after it before they close, so
        one is sent even when nothing was left to transcribe (the speaker paused before
        stopping and the hub had already committed everything).
        """
        end = self.buffer.size if cut is None else min(self.buffer.size, int(cut * RATE))
        audio = self.buffer[:end]
        self.buffer = self.buffer[end:]
        start = self.buffer_start
        self.buffer_start += end / RATE
        self.last_partial_text = ""
        result = await self._decode(audio, final=True)
        text = (result.text if result else "").strip()
        if not text:
            await self.send({"type": "whub.partial", "item_id": self.item_id, "text": ""})
            if forced:
                await self.send(
                    {
                        "type": "conversation.item.input_audio_transcription.completed",
                        "item_id": self.item_id,
                        "content_index": 0,
                        "transcript": "",
                    }
                )
            return
        item_id = self.item_id
        self.committed.append({"start": start, "end": start + end / RATE, "text": text})
        await self.send(
            {"type": "input_audio_buffer.committed", "item_id": item_id, "previous_item_id": self.previous_item}
        )
        await self.send(
            {
                "type": "conversation.item.input_audio_transcription.delta",
                "item_id": item_id,
                "content_index": 0,
                "delta": text,
            }
        )
        await self.send(
            {
                "type": "conversation.item.input_audio_transcription.completed",
                "item_id": item_id,
                "content_index": 0,
                "transcript": text,
            }
        )
        self.previous_item = item_id
        self.item_id = self._new_item()

    async def step(self) -> None:
        """One scheduling tick: commit on a pause, otherwise refresh the partial."""
        duration = self.buffer.size / RATE
        if self.force_commit:
            self.force_commit = False
            await self.commit(forced=True)
            return
        if duration < MIN_PARTIAL_AUDIO or not self.dirty:
            return
        if time.monotonic() - self.last_partial < PARTIAL_INTERVAL and duration < MAX_UTTERANCE:
            return
        spans = await asyncio.to_thread(speech_spans, self.buffer)
        if not spans:
            if duration > 2.0:
                # Only silence so far: drop it, keeping a little lead-in.
                keep = int(RATE * 0.5)
                self.buffer_start += (self.buffer.size - keep) / RATE
                self.buffer = self.buffer[-keep:]
            self.dirty = False
            return
        last_end = spans[-1][1]
        if duration - last_end >= COMMIT_SILENCE:
            await self.commit(min(duration, last_end + 0.25))
            return
        if duration >= MAX_UTTERANCE:
            # No pause yet: cut at the widest gap between speech regions, if any.
            gaps = [(spans[i + 1][0] - spans[i][1], spans[i][1]) for i in range(len(spans) - 1)]
            cut = max(gaps)[1] + 0.1 if gaps and max(gaps)[0] > 0.2 else None
            await self.commit(cut)
            return
        self.dirty = False
        self.last_partial = time.monotonic()
        result = await self._decode(self.buffer.copy(), final=False)
        text = (result.text if result else "").strip()
        if text != self.last_partial_text:
            self.last_partial_text = text
            await self.send({"type": "whub.partial", "item_id": self.item_id, "text": text})

    async def finish(self, *, notify: bool) -> None:
        from .app import finish_transcript

        if self.buffer.size and await asyncio.to_thread(speech_spans, self.buffer):
            await self.commit()
        text = " ".join(item["text"] for item in self.committed).strip()
        if text and self.session_audio and len(self.committed) > 1:
            text = await self._final_pass() or text
        self.session_audio = None
        row = None
        cleanup_payload: dict[str, Any] | None = None
        raw_text = None
        if text:
            result = TranscriptionResult(
                text=text,
                detected_language=self.language,
                language_probability=None,
                task="transcribe" if self.language == "en" else "translate",
                duration_s=round(self.total_seconds, 2),
                segments=[{"id": i, **item} for i, item in enumerate(self.committed)],
                model=self.model,
            )
            row, cleanup, raw_text = await finish_transcript(
                self.app,
                self.device["id"],
                result,
                self.decode_ms,
                "live",
                self.ws.headers.get("user-agent"),
                self.options,
            )
            text = result.text
            cleanup_payload = cleanup.as_dict()
        if notify:
            await self.send(
                {
                    "type": "whub.session.done",
                    "text": text,
                    "raw_text": raw_text,
                    "transcription_id": row["id"] if row else None,
                    "transcription": row,
                    "cleanup": cleanup_payload,
                    "duration": round(self.total_seconds, 2),
                    "processing_ms": self.decode_ms,
                    "model": self.model,
                }
            )


# --------------------------------------------------------------------------- endpoint


def _device_key(websocket: WebSocket) -> str | None:
    authorization = websocket.headers.get("authorization") or ""
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    if websocket.headers.get("x-api-key"):
        return websocket.headers["x-api-key"].strip()
    # Browsers cannot set headers on a WebSocket; OpenAI's browser convention passes the
    # key as a subprotocol instead.
    for protocol in websocket.scope.get("subprotocols") or []:
        if protocol.startswith("openai-insecure-api-key."):
            return protocol.split(".", 1)[1]
    # Deliberately no ?api_key= query parameter: URLs end up in proxy and browser logs.
    return None


async def _authenticate(websocket: WebSocket) -> dict[str, Any] | None:
    app = websocket.app
    key = _device_key(websocket)
    if key:
        return await asyncio.to_thread(app.state.db.get_device_by_key_hash, hash_device_key(key))
    session = websocket.scope.get("session") or {}
    if session.get("admin") is not True or app.state.setup_required:
        return None
    # A cookie-authenticated socket must come from the dashboard's own origin; otherwise
    # any page the admin visits could open one with their cookie.
    origin = websocket.headers.get("origin") or ""
    if not origin or urlparse(origin).netloc.lower() != (websocket.headers.get("host") or "").lower():
        return None
    return await asyncio.to_thread(app.state.db.get_device, app.state.web_device_id)


def register(app: FastAPI) -> None:
    app.state.live_sessions = 0

    @app.websocket("/v1/realtime")
    async def realtime(websocket: WebSocket) -> None:
        offered = websocket.scope.get("subprotocols") or []
        subprotocol = "realtime" if "realtime" in offered else None
        device = await _authenticate(websocket)
        await websocket.accept(subprotocol=subprotocol)

        async def reject(code: str, message: str, close_code: int) -> None:
            await websocket.send_text(
                json.dumps({"type": "error", "error": {"type": "invalid_request_error", "code": code, "message": message}})
            )
            await websocket.close(code=close_code)

        if device is None:
            await reject("invalid_api_key", "Invalid, revoked or missing API key.", 4401)
            return
        if not app.state.engine.models_loaded and app.state.manager.status()["state"] != "ready":
            # The first decode loads the model; that is fine, but say so.
            logger.info("live session started before the model finished loading")
        if app.state.live_sessions >= MAX_SESSIONS:
            await reject("server_busy", "Too many live sessions are open. Try again shortly.", 4429)
            return
        try:
            rate = int(websocket.query_params.get("sample_rate") or DEFAULT_INPUT_RATE)
        except ValueError:
            rate = 0
        if rate not in ALLOWED_RATES:
            await reject("invalid_sample_rate", f"sample_rate must be one of {ALLOWED_RATES}.", 4400)
            return
        # The same per-request options as the upload endpoints, as query parameters.
        from .options import parse_request_options

        try:
            options = parse_request_options({}, websocket.query_params)
        except ApiError as exc:
            await reject(exc.code or "invalid_option", exc.message, 4400)
            return

        app.state.live_sessions += 1
        session = LiveSession(app, websocket, device, rate, options)
        await session.send({"type": "transcription_session.created", "session": session.describe()})
        closed = asyncio.Event()

        async def reader() -> None:
            try:
                while not session.finishing:
                    message = await websocket.receive()
                    if message["type"] == "websocket.disconnect":
                        break
                    data = message.get("bytes")
                    if data is not None:
                        if len(data) > MAX_FRAME_BYTES:
                            await session.error("frame_too_large", "Send audio in frames under 1 MB.")
                            continue
                        session.add_pcm16(data)
                    elif message.get("text") is not None:
                        if len(message["text"]) > 2 * MAX_FRAME_BYTES:
                            await session.error("frame_too_large", "Send audio in frames under 1 MB.")
                            continue
                        await session.handle_text(message["text"])
            except (WebSocketDisconnect, RuntimeError):
                pass
            finally:
                closed.set()

        reader_task = asyncio.create_task(reader())
        notify = True
        try:
            while True:
                if closed.is_set() and not session.finishing:
                    notify = False  # the client went away; still store what was said
                    break
                if session.finishing:
                    break
                if session.limit and session.total_seconds >= session.limit:
                    await session.error("audio_too_long", "The session reached the maximum audio length.")
                    break
                if time.monotonic() - session.last_audio > IDLE_TIMEOUT:
                    await session.error("idle_timeout", "No audio for 10 minutes; closing.")
                    break
                try:
                    await session.step()
                except Exception as exc:
                    logger.warning("live decode failed (%s)", type(exc).__name__)
                    await session.error("inference_failed", "Transcription failed.")
                    await asyncio.sleep(1.0)
                await asyncio.sleep(TICK)
            await session.finish(notify=notify)
        finally:
            app.state.live_sessions -= 1
            reader_task.cancel()
            try:
                await websocket.close()
            except Exception:
                pass
