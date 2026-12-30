# Architecture

Whisper Hub is a single Python process: FastAPI serves the OpenAI-compatible
audio API, the admin API, the pairing pages and a small vanilla-JS dashboard.
SQLite stores devices, pairing codes, transcripts and settings. Audio bytes are
decoded from memory with PyAV and never written to disk.

## Request flow

```
client (API key) ──► BodyLimitMiddleware ──► /v1/audio/{transcriptions,translations}
                         │                        │
                         │                        ▼
                         │              in-memory multipart parse
                         │                        │
                         │                        ▼
                         │              faster-whisper decode_audio()
                         │                        │
                         │                        ▼
                         │                language detection
                         │                  ├─ English  → transcribe (Whisper or Parakeet)
                         │                  └─ other    → translate with Whisper
                         │                        │
                         ▼                        ▼
                   optional text cleanup ◄── store transcript + metadata
                     (LLM, off by default)        │
                         │                        │
                         ▼                        ▼
                       json / text / verbose_json / srt / vtt
```

- The decoder enforces `max_audio_seconds` on the container's declared duration
  and on the decoded sample count. Upload bytes alone are not a safe limit: a
  small low-bitrate file can decode to hours of audio.
- Segments Whisper produced from noise rather than speech (a high no-speech
  probability plus a stock phrase such as "Thank you.") are dropped before the
  text is stored.
- With cleanup enabled, the transcript is sent to the configured
  OpenAI-compatible chat endpoint. A failure or timeout returns the original
  text; both versions are stored (`text` and `raw_text`).

- `/v1/audio/translations` shares the same policy as `/v1/audio/transcriptions`.
- Every response includes `X-Whub-Detected-Language`, `X-Whub-Task` and, when
  text was stored, `X-Whub-Transcription-Id`.
- Apple Shortcuts user agents default to plain text, because a Shortcut shows
  the raw response body.
- The inference limiter has two lanes. The interactive lane (`max_concurrency`
  slots) serves dictation and live partials. Long audio (over two minutes) and
  background jobs use one extra bulk slot instead of queueing in front of
  dictation; CTranslate2 interleaves concurrent calls per 30-second window, so a
  short clip waits for at most one window of a long file.
- `stream=true` on a transcription request returns server-sent events. The
  engine reports each segment through a callback as faster-whisper decodes it;
  the callback runs in the worker thread and posts to an asyncio queue.
- Model loading, idle unload and hot swaps run in separate threads so the event
  loop stays responsive.
- The idle unload runs inside the engine, under its in-flight lock, so it can
  never free a model while a request is decoding. A failed hot swap unloads the
  half-loaded replacement instead of leaving its weights resident.
- `GET /healthz` is liveness (always 200); `GET /readyz` is readiness (503 until
  a model is loaded and setup is finished).

## Live transcription

`/v1/realtime` is a WebSocket. It authenticates with a device key (header,
`X-API-Key`, the `openai-insecure-api-key.<key>` subprotocol, or the dashboard
session cookie when the `Origin` matches the hub) and accepts PCM16 audio at the
rate given in `sample_rate`, which a small linear resampler converts to 16 kHz.

The session keeps the current utterance in memory:

1. Silero VAD (bundled with faster-whisper, about 30 ms for 20 s of audio) finds
   the speech regions; a pure-energy fallback covers a missing VAD.
2. While speech continues, the utterance is re-decoded greedily (`beam_size=1`)
   every 0.6 s and sent as a `whub.partial` event.
3. After about 0.9 s of silence the utterance is decoded once more with the
   configured beam and committed (`...transcription.completed`). Uploads
   longer than 24 s are cut at the widest gap.
4. `whub.finish` (or the socket closing) ends the session. Sessions up to five
   minutes are decoded once more as a whole for the stored note; longer ones
   keep the committed text. Cleanup, storage and forwarding then run exactly
   as for a normal request.

A browser gets its audio from an `AudioWorklet` (`static/pcm-worklet.js`) that
emits 16-bit PCM frames of about 100 ms.

## Whisper Live (PWA)

`webapp.py` serves `/app/` (the page, with versioned asset URLs), its manifest
and a service worker at `/app/sw.js` so the worker's scope is the app. The page
(`static/live/`) stores a device key in `localStorage`, authenticates the socket
with the `openai-insecure-api-key.<key>` subprotocol and reuses
`static/pcm-worklet.js`. The worker caches only the app shell and versioned
assets; API calls and the socket always go to the network. Auto-copy builds a
`ClipboardItem` from a promise inside the Stop tap, which Safari allows to
resolve after the final text arrives.

## Background jobs

`POST /v1/audio/jobs` validates the upload, stores a `jobs` row and returns
`202`. A single worker (`jobs.py`) decodes queued jobs one at a time in the
bulk lane, writing progress from the segment callback at most every two
seconds. Results (text plus timed segments, so subtitles can be fetched later)
are stored in the row. The audio lives in a dictionary in memory only: a
restart marks unfinished jobs as failed. The dashboard uses the same manager
through `/api/admin/jobs`.

## Request options

`options.py` reads hub-specific fields next to the OpenAI ones on the audio
endpoints (`cleanup`, `cleanup_profile`, `title`, `tags`, `star`, `save`), from
the multipart form or the query string. They are validated before decoding.
`finish_transcript` passes the cleanup choice to `TextCleaner.clean`, which picks
the profile's prompt and reports an unknown profile or a missing cleanup model
as a warning rather than an error. Note fields are written right after the
insert and before forwarding, so destinations see them; `save=false` skips
storage and forwarding. The JSON response adds `id` and `raw_text` so clients
that cannot read headers (Apple Shortcuts) can edit the note afterwards through
the device-scoped `/v1/notes` endpoints in `notes.py`.

## Dictionary

`dictionary.py` compiles the `dictionary` table into one case-insensitive pattern,
rebuilt after every change. `finish_transcript` applies it to the text and its
segments before cleanup and to the cleaned text again afterwards; live sessions
also apply it to partials and committed utterances. It works on text because
Parakeet accepts no hints; Whisper and the cleanup model get the words as hints too.

## Forwarding

`forwarding.py` holds the destinations in the `destinations` table. After a
transcript is stored, `Forwarder.dispatch` schedules one background task per
matching destination (all devices, or a chosen set). HTTP destinations are
retried after 0, 5 and 30 s; a webhook with a secret is signed with
`HMAC-SHA256`. Markdown destinations append to or create files under a
configured folder, with device names and tags reduced to safe file names. Each
attempt's outcome is recorded on the destination row. A delivery failure never
affects the transcription request.

## Language policy

1. Whisper detects the spoken language from the first pass.
2. English audio is transcribed as English and is never sent through the
   translate task. A low-confidence non-English result is re-decoded as English
   when English is a plausible alternative (`lang_confidence`).
3. Everything else uses the translation model (`translate_model`, or the main
   model when it is translatable). Only the translation is consumed and stored.
4. If the optional Parakeet engine is enabled, English is transcribed by
   Parakeet after Whisper's language head has detected English. Whisper still
   translates other languages. A Parakeet failure falls back to Whisper for that
   request.
5. Clients may send a `language` hint; it is ignored unless
   `honor_client_language` is enabled.

Distil and Turbo models cannot translate. The catalog marks them and the UI and
settings validation refuse to use them as the translation model.

## Data model

SQLite (`data/whisper.db`, mode 0600) has these tables:

| table | contents |
| --- | --- |
| `devices` | name, kind, status, SHA-256 hash and prefix of the per-device key, timestamps, last-seen IP/user agent, custom vocabulary |
| `pairing_codes` | hashed one-time pairing codes with a 15-minute expiry |
| `transcriptions` | text, original text before cleanup or edit, detected language, probability, task, duration, processing time, model, endpoint, cleanup status/model/time, title, starred, edited_at |
| `transcriptions_fts` | FTS5 index over transcript text (external-content) |
| `tags`, `transcription_tags` | tag names and the notes they are on |
| `jobs` | background job status, progress and stored result; no audio |
| `destinations` | forwarding destinations, their config and last delivery outcome |
| `dictionary` | shared words and the ways they are misheard |
| `settings` | key/value runtime settings, scrypt admin-password hash, setup flag |

Schema changes are versioned in `PRAGMA user_version` and applied in order on
start, so existing databases gain new columns without losing data.

Settings resolution is `WHUB_*` environment variable → `settings` table →
built-in default. Host, port and data directory are environment/CLI only.
Changing a model-related setting loads a replacement engine in the background;
the old engine keeps serving until the new one is ready, then the swap is
atomic. A failed load records an error and leaves the old engine untouched.

Passwords are hashed with `hashlib.scrypt` (N=2^14, r=8, p=1). Dashboard
sessions are signed cookies; "sign out all sessions" rotates the signing key.
Device API keys are random `whk_…` tokens; only their SHA-256 hash is stored.

## First-run setup

If no `WHUB_ADMIN_PASSWORD` and no password hash exist, the server enters setup
mode. It writes a one-time token to `data/setup_token` (0600) and logs a
`/setup?token=…` URL. Admin APIs return `409 setup_required` until the wizard
finishes. A legacy `data/admin_password` file is hashed into the database on
startup and left in place so existing installations keep working.

## Privacy

- Audio is read into memory and released after decoding. There is no audio
  file, cache or temp spool. The container mounts `/tmp` as tmpfs as defence in
  depth.
- Transcript text is stored to provide the shared searchable history; the
  dashboard can delete one entry or all history and export it as
  Markdown/JSON/CSV.
- Background jobs keep their audio in memory until the job finishes. The result
  is stored, not the audio.
- Forwarding sends transcript text to the configured destination. A Markdown
  destination writes it to files on the server.
- Logs never include transcript text or audio. Model failures log the exception
  type/message only.
- The optional Parakeet/Photon runtime is third-party software. When enabled it
  sends usage telemetry (hostname, GPU, request counts; no audio or text) to
  `api.moondream.ai`. Whisper-only setups make no outbound calls except model
  downloads from Hugging Face.
