# Whisper Hub

One self-hosted Whisper server for all your devices. Point any
OpenAI-compatible dictation app at it, pair each device with its own API key,
and read every transcript in one shared, searchable history.

**Why:** phones, computers and keyboards each have their own transcription
service, their own history and their own API key. Whisper Hub gives them one
endpoint. Audio stays in memory; only English text is stored. No account, no
cloud, no audio files.

![Dashboard overview](docs/screenshots/overview-desktop.png)

## Features

- OpenAI-compatible `POST /v1/audio/transcriptions` and
  `POST /v1/audio/translations`, plus `GET /v1/models`.
- English-only by default: no language detection, no translation and no extra
  models. Non-English speech (detect and translate to English) is an opt-in
  toggle.
- Per-device API keys, QR-code pairing, revoke/re-pair without touching other
  devices.
- Shared history with full-text search, device filters and per-entry detail.
- Notes on top of history: edit a transcript (the original is kept), add a
  title, star it, tag it, and export what you are looking at as Markdown.
- Live dictation in the dashboard: text appears while you speak, and the saved
  note is re-decoded as a whole for accuracy.
- [Whisper Live](#whisper-live-the-installable-app), an installable web app
  (PWA) for live dictation on phones and computers. It signs in with a device
  key, copies the result and keeps a short local list; Space starts and stops it
  on a computer. Needs HTTPS with a certificate the device trusts.
- Realtime streaming for OpenAI-Realtime clients such as the Dictate keyboard
  on Android (`/v1/realtime`).
- Per-request options (`cleanup`, `cleanup_profile`, `title`, `tags`, `star`,
  `save`) and named cleanup profiles, so one Shortcut can offer "prompt for an
  AI" next to plain dictation.
- Background jobs for long recordings, so a 30-minute file never blocks a quick
  dictation from another device or trips a proxy timeout.
- Forwarding: send finished transcripts to a webhook, an ntfy push or a Markdown
  folder (for example an Obsidian vault), for all devices or just some.
- Usage stats: audio minutes, words and median/p95 latency, per device.
- A shared [dictionary](#dictionary) that corrects names and jargon with every
  model, plus per-device vocabulary hints for Whisper.
- Select transcripts in the history (or everything a filter matches) to delete,
  star or export them together.
- Time saved: how much longer typing your transcripts would have taken at your
  own typing speed.
- One-click key rotation per device.
- Optional LLM text cleanup that removes "um", "like" and other fillers from the
  finished transcript (off by default; local server or hosted API).
- A device notes API (`POST /v1/notes`, `PATCH /v1/notes/{id}`) for saving or
  fixing text from a client, and Apple Shortcuts guides with a basic shortcut
  plus optional add-ons (hub health check, modes, after-transcript menu).
- No stored audio. Uploads are parsed in memory and discarded.
- Web UI for first-run setup, model selection, hardware detection, live model
  status and all runtime settings.
- Background hot model swap: the old engine keeps serving while a new model
  downloads and loads, then the swap is atomic.
- Optional [Parakeet Ultra](#optional-parakeet-ultra) English engine for faster
  English dictation (proprietary runtime, telemetry disclosed below).

<table>
<tr>
<td><img src="docs/screenshots/setup-wizard-desktop.png" alt="First-run setup wizard"></td>
<td><img src="docs/screenshots/settings-desktop.png" alt="Settings page"></td>
</tr>
<tr>
<td><img src="docs/screenshots/history-desktop.png" alt="Searchable history"></td>
<td><img src="docs/screenshots/devices-desktop.png" alt="Paired devices"></td>
</tr>
<tr>
<td><img src="docs/screenshots/live-desktop.png" alt="Live dictation in the dashboard"></td>
<td><img src="docs/screenshots/forwarding-desktop.png" alt="Forwarding destinations"></td>
</tr>
</table>

## English-only by default

The hub assumes English dictation. Language detection and translation are off,
so no translation model is downloaded or loaded and Parakeet users need no
Whisper model at all. Turning on **Non-English speech** in Settings (or the
first-run wizard) enables the previous hybrid behaviour: Whisper detects the
language and non-English clips are translated to English.

Measured with the `small` Whisper model and Parakeet on a CUDA GPU, enabling it
costs about 290 MB extra VRAM, 170 MB extra RAM and 0.5 s extra startup, and an
English clip takes about 80 ms longer (135 ms vs 56 ms).

## Quick start

### Prebuilt image (no clone)

```bash
# CPU
docker run -d --name whisper-hub -p 8765:8765 -v whisper-hub-data:/data \
  -v whisper-hub-models:/home/app/.cache/huggingface \
  --tmpfs /tmp --restart unless-stopped ghcr.io/mekanismvibe/whisper-hub:latest
# NVIDIA GPU (needs the NVIDIA Container Toolkit)
docker run -d --name whisper-hub --gpus all -p 8765:8765 -v whisper-hub-data:/data \
  -v whisper-hub-models:/home/app/.cache/huggingface \
  --tmpfs /tmp --restart unless-stopped ghcr.io/mekanismvibe/whisper-hub:cuda

docker exec whisper-hub cat /data/setup_token   # then open http://<server>:8765/setup?token=<token>
```

The prebuilt images are `linux/amd64`. On ARM64, use the compose build below.
The second volume keeps downloaded models across container upgrades.

### Docker (CPU)

```bash
git clone https://github.com/mekanismvibe/whisper-hub.git
cd whisper-hub
docker compose up -d --build
docker compose logs -f whisper-hub
```

Open the `/setup?token=…` URL printed in the logs. The token is also in the
data volume; print it with:

```bash
docker compose exec whisper-hub cat /data/setup_token
```

The log URL contains the container hostname. From the Docker host, replace it
with `http://localhost:8765` and keep the `?token=…` part. To publish a different
host port, set `WHUB_HTTP_PORT` (e.g. `WHUB_HTTP_PORT=9000 docker compose up -d`).

A fresh container reports `unhealthy` until the setup wizard is finished and a
model is loaded. That is deliberate: the health check probes `/readyz`, so
Docker shows a hub that cannot transcribe yet. `restart: unless-stopped` is not
affected, but `docker compose up --wait` will wait for the wizard.

### Docker (NVIDIA GPU)

Install the NVIDIA Container Toolkit, then:

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up -d --build
```

The GPU image installs the CUDA wheels and requests one NVIDIA device. Choose
`cuda` in the wizard or later in Settings.

### uv

```bash
git clone https://github.com/mekanismvibe/whisper-hub.git
cd whisper-hub
uv sync                 # CPU
# uv sync --extra cuda  # NVIDIA wheels; the hub preloads cuBLAS/cuDNN itself
# Without the cuda extra, a GPU host falls back to the CPU automatically.
uv run whisper-hub
```

Data lives in `./data` by default. `--host` and `--port` override
`WHUB_HOST`/`WHUB_PORT`.

## First-run wizard

On a fresh instance the server has no admin password, so it prints:

```
First-run setup is required. Open http://<host>:8765/setup?token=…
```

The same one-time token is written to `data/setup_token`. The wizard then:

1. Sets the dashboard password (scrypt-hashed, at least 8 characters).
2. Shows detected hardware: CUDA GPU and VRAM (when available), CPU cores and
   RAM, and recommends a model.
3. Lets you pick the main model, English engine and (optionally) non-English
   speech detection with a translation model.
4. Asks for the public URL (prefilled from the request) and an optional HTTPS
   URL used behind a reverse proxy.
5. Signs you in and starts the model download/load in the background.

Until the wizard finishes, admin APIs answer `409 setup_required`. A legacy
`data/admin_password` file is migrated into the database automatically and
keeps working; you can delete it afterwards.

## Pairing a device

1. Open **Devices → Add device**, name it and choose its kind.
2. Scan the QR code, or open the pairing link on the device.
3. Follow the generated steps. The device key is shown once; send it as
   `Authorization: Bearer whk_…` (or `X-API-Key`).

Each device can be revoked, re-paired or deleted independently. Deleting a
device keeps its history as "Deleted device" unless you also tick the history
checkbox.

## Live dictation

Open **Record → Live** in the dashboard, tap the button and start talking. The
hub shows two kinds of text: what you have finished saying (committed, in normal
type) and what it is still working out (the partial, in grey italics). When you
pause for about a second it commits the sentence and moves on; tap the button
again to finish. Closing the window mid-session is fine: the note is still saved.
`https://your-hub/#/live` opens the dashboard straight into Live mode, for a
bookmark or an Apple Shortcut.

The realtime socket takes the same [request options](#request-options) as query
parameters (`cleanup`, `cleanup_profile`, `title`, `tags`, `star`, `save`).

Whisper and Parakeet are not streaming models, so the hub streams the practical
way: it keeps the current utterance in memory, re-decodes it quickly a few times
a second for the partial, and decodes it properly once you pause. When the
session ends, sessions up to five minutes are decoded once more as a whole, so
the saved note has the same accuracy as an uploaded file.

Other clients can use the same stream. It is a WebSocket at `/v1/realtime`
authenticated like the REST API (`Authorization: Bearer whk_…`, `X-API-Key`, or
the OpenAI-style `openai-insecure-api-key.<key>` subprotocol for browsers):

```
ws://your-hub.lan:8765/v1/realtime?sample_rate=16000
```

- **Send** raw PCM16 little-endian mono audio as binary frames at the rate given
  in `sample_rate` (8000 to 96000 Hz; the hub resamples to 16 kHz), or JSON
  `input_audio_buffer.append` events with base64 audio.
- **Receive** JSON events named after OpenAI's Realtime API:
  `transcription_session.created`, `whub.partial` (interim text),
  `input_audio_buffer.committed`,
  `conversation.item.input_audio_transcription.delta` and `.completed`, and
  finally `whub.session.done` with the stored note.
- **Control** with `input_audio_buffer.commit` (end the utterance now),
  `input_audio_buffer.clear` (drop uncommitted audio),
  `transcription_session.update` (set a prompt) and `whub.finish` (end and save).

Up to four live sessions run at once. Audio is never stored; a session becomes
one history entry, the same as any other dictation.

### Whisper Live: the installable app

<img src="docs/screenshots/live-app-mobile.png" alt="Whisper Live: connect, recording with live text, finished and copied" width="720">

`https://your-hub/app/` is the same live dictation as a standalone web app (a
PWA) for phones and computers. It signs in with a **device key** instead of the
dashboard password, so each phone or laptop gets its own key and its notes show
up under that device.

**It needs HTTPS with a certificate your device trusts.** Browsers only allow
the microphone, installing and offline support on secure pages. Use a public
certificate (Let's Encrypt through your reverse proxy), or your own CA (for
example Caddy's local CA, or mkcert) installed and trusted on every device that
runs the app. On iPhone and iPad, install the CA profile and then switch it on
under **Settings → General → About → Certificate Trust Settings**; on Android,
add it under **Security → Encryption & credentials → Install a certificate → CA
certificate**. If the browser shows a certificate warning, the app will not
install properly or keep working offline. See
[HTTPS behind a reverse proxy](#https-behind-a-reverse-proxy).

1. Open `https://your-hub/app/` in Safari (iPhone, iPad, Mac), Chrome (Android,
   desktop) or Edge, and install it: **Share → Add to Home Screen** on iOS,
   **Install app** in Chrome or Edge, **File → Add to Dock** in Safari on the Mac.
2. Open the installed app and paste the device's API key or a pairing link. The
   pairing page also has an **Open Whisper Live** button that hands the key over
   in the URL fragment (never sent to the server). On iPhone and iPad the Home
   Screen app has its own storage, so paste the key inside it.
3. Talk. Committed text and the grey partial appear as you speak; tap again to
   finish. On a computer, **Space** starts and stops recording while the app has
   focus. The final text is copied to the clipboard, saved to the history and
   kept in a short **Recent** list on the device.

The arrow icon at the top opens the full dashboard in the browser; it asks for the
dashboard password if you are not signed in there.

**Default / Prompt / Raw** above the button choose the cleanup for the next
session (Prompt uses the `prompt` profile, Raw skips cleanup). Settings can turn
off auto-start, auto-copy, the screen wake lock and saving to the history.

The app tries to start recording as it opens (and when you come back to it after
a minute). Browsers decide whether that is allowed without a tap; when they say
no, the button pulses and one tap starts it. It needs HTTPS (browsers only
allow the microphone on secure pages, `localhost` excepted), it cannot type into
other apps, and on iPhone recording stops when you switch apps.

## Long recordings: background jobs

A long file sent to `/v1/audio/transcriptions` keeps its HTTP request open for
as long as the transcription takes. That is fine on a LAN, but reverse proxies
often time out, and with one model slot every other device waits behind it. For
those cases send the upload to `/v1/audio/jobs` instead. It answers `202`
immediately with a job id:

```bash
curl -sS http://localhost:8765/v1/audio/jobs \
  -H "Authorization: Bearer whk_your_device_key" \
  -F file=@meeting.m4a
# {"id": "job_…", "status": "queued", "duration": 1830.0, …}

curl -sS http://localhost:8765/v1/audio/jobs/job_… -H "Authorization: Bearer …"
# {"status": "running", "progress": 0.42, "processed_seconds": 770.0, …}

curl -sS "http://localhost:8765/v1/audio/jobs/job_…/result?response_format=srt" \
  -H "Authorization: Bearer …"
```

- `GET /v1/audio/jobs` lists a device's jobs; `DELETE /v1/audio/jobs/{id}`
  cancels a queued or running job and removes a finished one.
- Jobs run one at a time in a separate lane, so short dictations from any device
  keep going while a long file is processed. The same lane is used for any
  upload longer than two minutes.
- The job's text goes into the shared history like any other transcript, and the
  result can be fetched as `json`, `text`, `verbose_json`, `srt` or `vtt`.
- The audio is held in memory only. A restart loses queued jobs, and they are
  marked failed with that message on the next start. Up to 32 jobs (1 GB of
  audio in total) can wait.
- The dashboard shows running jobs on Overview, and **Record → Upload file**
  queues one from the browser.

## Streaming responses

Add `stream=true` to a transcription request to get OpenAI-style server-sent
events instead of one response at the end:

```
data: {"type": "transcript.text.delta", "delta": "And so, my fellow"}
data: {"type": "transcript.text.delta", "delta": " Americans,"}
data: {"type": "transcript.text.done", "text": "And so, my fellow Americans,"}
```

## Forwarding

Settings → **Forwarding** sends every finished transcript somewhere else. Each
destination takes all devices or only the ones you pick, can be paused, and has
a **Test** button. Delivery runs in the background with a few retries and never
delays or fails the transcription itself.

- **Webhook** — `POST` with a JSON body to any URL (n8n, Home Assistant, Zapier,
  your own script):

  ```json
  {
    "event": "transcription.created",
    "transcription": {
      "id": 42, "created_at": "…", "text": "…", "raw_text": null, "title": null,
      "tags": [], "device": {"id": 3, "name": "Pixel 9", "kind": "android"},
      "detected_language": "en", "task": "transcribe", "audio_duration_s": 11.2,
      "processing_ms": 180, "model": "small", "endpoint": "transcriptions"
    },
    "hub": {"version": "0.1.0", "url": "https://whisper.example.com"}
  }
  ```

  With a signing secret the request carries
  `X-Whub-Signature: sha256=<HMAC-SHA256 of the body>`. Secrets and ntfy tokens
  are stored on the server and never sent back to the dashboard.
- **ntfy push** — a notification with the transcript on ntfy.sh or your own ntfy
  server. On ntfy.sh anyone who knows the topic can read it, so choose a topic
  that is hard to guess or use a protected topic with a token.
- **Markdown folder** — an absolute path on the server. Either append to a daily
  note (`2026-12-05.md`, optionally a subfolder per device) or write one file per
  note with front matter, which suits an Obsidian inbox. In Docker, mount the
  folder into the container first (for example `-v ~/Obsidian/Inbox:/notes`) and
  use the path inside the container.

Forwarding sends transcript text to wherever you point it. That is the point,
but it is also the one place text leaves this server on its own.

## Notes

History entries are notes you can work with:

- **Edit text** in the entry drawer. The first edit keeps the text as Whisper
  produced it, shown next to the edited version.
- **Title, star and tags.** Stars and tags are filters in History, and the tag
  field suggests tags you already use.
- **Export** exactly what the current filters show as Markdown, JSON or CSV
  (History → Export, or Settings → Data for everything). Markdown groups notes
  by day with the device, title, tags and starred marker.

## Client guides

Every device can also use [Whisper Live](#whisper-live-the-installable-app), the
installable web app with live text (needs HTTPS with a certificate the device
trusts). The guides below cover the native apps and Shortcuts.

### iPhone / iPad — Apple Shortcuts

1. Open **Shortcuts** and create a shortcut, e.g. “Dictate to Whisper Hub”.
2. Add **Get Contents of URL**:
   - URL: `http://your-hub.lan:8765/healthz`
   - Method: **GET**. No header: `/healthz` needs no key.
3. Add **If** — **Contents of URL** **contains** `"ok":true`:
   - Put the next steps inside the If branch.
   - In **Otherwise**, add **Show Alert** (“Whisper Hub is down — try again later”)
     and **Stop This Shortcut**.
   - **End If**.
4. Add **Record Audio** and keep **Audio Quality** on **Normal** (AAC, about a
   tenth of the size of Very High's WAV and transcribed the same). Allow
   microphone access on first run.
5. Add **Get Contents of URL**:
   - URL: `https://your-hub.example.com/v1/audio/transcriptions`
   - Method: **POST**, Request Body: **Form**
   - Field `file` = **Recorded Audio** (type File)
   - Field `model` = `whisper-1`
   - Field `response_format` = `text`
   - Header `Authorization` = `Bearer whk_…`
6. Add **Get Text from Input** → **Copy to Clipboard** → **Show Notification**.

The health check reads the body instead of relying on the request failing: a
reverse proxy such as Caddy in front of a stopped hub still answers with a 502
error page, so the request itself succeeds. Use `/healthz` rather than
`/readyz` — `/readyz` reports not ready while the model is idle-unloaded, even
though the hub loads it on the next request. It costs a fraction of a second and
cannot catch the hub going down mid-recording.

The server returns plain text to Shortcuts by default, so the notification and
clipboard contain only the transcript. Plain HTTP on a private LAN works; allow
the local-network permission prompt on first use.

That is a complete shortcut. The extras below are optional and independent; the
pairing page and Settings → Setup show them as collapsed sections.

<details>
<summary><b>Live text</b> — jump to the hub's Live page</summary>

A shortcut cannot show text (or extra buttons) while Record Audio runs, and the
audio only reaches the hub when you stop. For text as you speak, make a second
shortcut with one action, **Open URLs** `https://your-hub.example.com/#/live`,
and keep it next to the main one (Action Button folder, Home Screen, Control
Center). Or put a **Choose from Menu** (Record / Live text) in front of Record
Audio. `#/live` opens the dashboard recorder in Live mode; sign in once in
Safari, and use the HTTPS address, because Safari only allows the microphone
over HTTPS. `#/record` opens the normal recorder.
</details>

<details>
<summary><b>Modes</b> — prompt, raw, quick note, private</summary>

Add extra **Text** fields to the upload's form (see [Request
options](#request-options)), duplicate the shortcut once per mode and keep the
copies in an Action Button folder:

| Shortcut | Extra fields |
| --- | --- |
| Dictate | none |
| Prompt (for an AI) | `cleanup_profile` = `prompt` |
| Raw | `cleanup` = `off` |
| Quick note | `tags` = `note`, `star` = `true` |
| Private | `save` = `false` |
</details>

<details>
<summary><b>After-transcript menu</b> — Copy, Share, Save as note, Without cleanup</summary>

1. Change `response_format` to `json`. The answer is
   `{"text", "id", "raw_text", "cleanup"}`.
2. After the upload, **Set Variable** `Result` to **Contents of URL**, and remove
   Get Text from Input, Copy to Clipboard and Show Notification.
3. **Choose from Menu** with four items, each starting with **Get Dictionary
   Value** from `Result`:
   - **Copy**: `text` → **Copy to Clipboard**.
   - **Share**: `text` → **Share**.
   - **Save as note**: `id` → **Ask for Input** (“Title”) → **Get Contents of
     URL** `https://your-hub.example.com/v1/notes/<id>`, Method **PATCH**,
     header `Authorization: Bearer whk_…`, JSON body `title` = Provided Input,
     `starred` = true (Boolean).
   - **Without cleanup**: `raw_text` → **Copy to Clipboard**. Instant: the hub
     kept the transcript from before cleanup, nothing is uploaded again. PATCH
     the note with `{"text": raw_text}` to change the saved note too.

With `save=false` there is no note (`id` is null); **POST**
`/v1/notes` with `{"text": …, "title": …, "starred": true}` saves one on demand.
</details>

### Android — Dictate keyboard

Install **Dictate**, enable its keyboard in Android's input settings, and add an
OpenAI-compatible provider:

- Base URL: `http://your-hub.lan:8765/v1/` (keep the trailing `/v1/`)
- API key: the device's `whk_…` key
- Model: `whisper-1`
- Language: auto-detect

Text is inserted at the cursor.

For live text while you speak, turn on **Real-time streaming** for this provider
and Dictate's global real-time switch. Dictate then streams to the hub's
`/v1/realtime` socket instead of uploading the clip when you stop.

### Desktop

- **OpenWhispr** (macOS/Windows/Linux): Settings → Providers → Custom. Base URL
  `http://your-hub.lan:8765/v1/`, model `whisper-1`, device key. It pastes the
  result at the cursor.
- **VoiceInk** (macOS): custom OpenAI-compatible model with the full endpoint
  `…/v1/audio/transcriptions`. Its connection test may reject plain HTTP on a
  LAN address; use your HTTPS URL if you have one.
- **Whispering**: add a custom OpenAI connection with the base URL and key. It
  copies text rather than pasting.

## Dictionary

Teach the hub a word and it is always written your way. In
[Whisper Live](#whisper-live-the-installable-app), tap the book next to the
settings icon to add, edit and delete words. Each entry is the word as it should
be written, plus (optionally) what the model tends to hear instead:

| Word | Misheard as | Effect |
| --- | --- | --- |
| `TinyASR` | | "tiny asr", "Tiny ASR" → `TinyASR` |
| `Kubernetes` | `cooper netties` | "cooper netties" → `Kubernetes` |

Select a wrong word in the transcript before tapping the book to fill in the
second field. The dictionary is shared by every device and works with every model
because it corrects the text itself: live text, uploads, jobs and subtitles. The
words are also sent as hotwords to Whisper and added to the text cleanup prompt,
so with cleanup on they reach your cleanup provider.

Any paired device can use the API: `GET`/`POST /v1/dictionary` and
`PATCH`/`DELETE /v1/dictionary/{id}` with `{"word": "…", "sounds_like": ["…"]}`.

## Custom vocabulary

Whisper spells unusual words better when it is told about them. Each device can
carry its own vocabulary (Devices → edit → **Custom vocabulary**); devices
without one use the hub-wide **Default vocabulary** in Settings. Both are passed
to Whisper as hotwords; Parakeet cannot use them and ignores them. Names, product terms and abbreviations work best, for
example `Proxmox, Kubernetes, Kubernetes Ingress`. A vocabulary is only a hint; the
[dictionary](#dictionary) above always applies.

## Text cleanup (optional)

Whisper writes down what it hears, including "um", "uh", "like", "well", false
starts, self-corrections ("Tuesday, no wait, Wednesday") and missing
punctuation. Text cleanup runs the finished transcript through a small language
model that removes those, keeps only the corrected version and fixes punctuation
while keeping your wording. It is **off by default**.

Enable it in Settings → **Text cleanup** and pick a provider:

- **Local server** — any OpenAI-compatible endpoint you run yourself, such as
  Ollama (`http://127.0.0.1:11434/v1`), llama.cpp server or LM Studio. No key
  needed, nothing leaves your network.
- **API provider** — a hosted OpenAI-compatible endpoint with an API key.

Both use `POST {base_url}/chat/completions`. You can add custom headers to the
request (for example `HTTP-Referer` or a gateway token); the key and any header
whose name looks like a secret are stored on the server and never sent back to
the dashboard. **Test cleanup** runs a sample through the current form values
before you save and shows what the model changed: removed words are struck
through and added words are highlighted.

**Thinking** sets how hard the model should think before it answers. It is sent
as `reasoning_effort`, which models that reason before replying (and the
servers that host them) accept.

- **Off** (the default) sends `reasoning_effort: "none"`. Reasoning models think
  unless told not to, often at full effort, which can add several seconds to
  every dictation. Cleanup is a light edit, and with the default prompt a fast
  model resolves fillers and self-corrections well without thinking.
- **Model default** sends nothing and leaves the choice to the model.
- **Low**, **Medium** and **High** ask for more thinking: slower, and only
  worth it if you rely on the model to untangle long, messy dictation.

If an endpoint does not know the field and rejects the request, the hub retries
without it and leaves it out of later requests, so this setting never breaks
cleanup on a model that has no thinking mode. The test result says when that
happened. If cleanup feels slow, check this setting first; the test result's
Thinking row shows what was actually sent.

Behaviour worth knowing:

- The cleaned text is what devices receive and what history shows; the original
  is kept alongside it (History → entry → **Original**).
- If the model is slow, unreachable or returns nothing, the request still
  succeeds with the original transcript. Responses carry
  `X-Whub-Cleanup: applied | failed | skipped` when cleanup is enabled.
- The transcript text is sent to whatever endpoint you configure. With a local
  server that is your own machine.
- The default prompt is deliberately light: fillers out, self-corrections
  resolved, punctuation fixed, no rewriting. You can edit the prompt in Settings.

**Profiles** are named alternative prompts that a client picks per request with
`cleanup_profile=<name>` (see [Request options](#request-options)). The hub ships
one, `prompt`, for dictating to an AI assistant or coding agent: it keeps every
instruction and constraint in order, writes file names and identifiers the way
they are typed ("app dot py" → `app.py`) and never answers the prompt itself.
Add, edit or remove profiles under the system prompt in Settings → Text cleanup
(up to 10; names are lowercase letters, digits, `-` and `_`); **Test cleanup**
can run any of them. A request that names a profile is cleaned up even while
cleanup is switched off, as long as a model is set.

## Choosing a model

Use the wizard's recommendation as a starting point:

| Hardware | Suggested main model |
| --- | --- |
| CUDA GPU with 6 GB+ free VRAM | `medium` (or `large-v3` when translation quality matters most) |
| Smaller CUDA GPU | `small` |
| CPU only | `base`, or `small` with 8+ cores and enough RAM |

`large-v3-turbo` and the distil models are fast but **cannot translate**. With
non-English speech enabled, choose a full model (for example `large-v3`) as the
translation model if you use one of them. English-only mode can use them alone.

Installed models appear in Settings with live status: downloading, loading,
ready or error. A failed load keeps the previous engine running.

## HTTPS behind a reverse proxy

Browser recording needs a secure origin. Terminate TLS with Caddy and proxy to
the hub:

```caddyfile
whisper.example.com {
    reverse_proxy 127.0.0.1:8765
}
```

Set the **HTTPS URL** in Settings to `https://whisper.example.com`; pairing
links and client guides will prefer it. The hub itself binds to
`0.0.0.0:8765` and does not need TLS certificates.

Browser recording, the dashboard's Live mode and Whisper Live all need the
certificate to be **trusted by the device**, not just present. A public domain
gets a Let's Encrypt certificate automatically. For a LAN-only name (`tls
internal` in Caddy, or mkcert), install the CA's root certificate on each phone
and computer that records in a browser; on iPhone and iPad also enable it under
Settings → General → About → Certificate Trust Settings.

## Environment variables

Runtime settings are normally managed in the web UI. An environment variable
takes precedence over the database and is shown read-only in the UI. Host,
port and data directory are environment/CLI only.

| Variable | Default | Purpose |
| --- | --- | --- |
| `WHUB_HOST` | `0.0.0.0` | Listen address (env/CLI only) |
| `WHUB_PORT` | `8765` | Listen port (env/CLI only) |
| `WHUB_DATA_DIR` | `./data` | SQLite, token and secret files (env/CLI only) |
| `WHUB_ADMIN_PASSWORD` | — | Initial dashboard password; setting it skips the wizard |
| `WHUB_MODEL` | `small` | Main Whisper model |
| `WHUB_TRANSLATE_MODEL` | main model | Model used for non-English audio |
| `WHUB_ENGLISH_ENGINE` | `whisper` | `whisper` or `parakeet` |
| `WHUB_PARAKEET_MODEL` | `moondream/parakeet-ultra` | Parakeet model id |
| `WHUB_NON_ENGLISH` | `false` | Enable language detection and translation |
| `WHUB_DEVICE` | `auto` | `auto`, `cpu` or `cuda` |
| `WHUB_COMPUTE_TYPE` | `auto` | e.g. `int8`, `int8_float16`, `float16` |
| `WHUB_CPU_THREADS` | `0` | 0 = library default |
| `WHUB_BEAM_SIZE` | `5` | Decoding beam size |
| `WHUB_TRANSLATE_BEAM_SIZE` | `5` | Decoding beam size for translations |
| `WHUB_MAX_CONCURRENCY` | `1` | Concurrent inference requests |
| `WHUB_MODEL_IDLE_UNLOAD_SECONDS` | `0` | Unload after idle; 0 = never |
| `WHUB_MAX_UPLOAD_MB` | `100` | Upload limit |
| `WHUB_MAX_AUDIO_SECONDS` | `1800` | Longest clip that will be decoded; 0 = no limit |
| `WHUB_DEFAULT_VOCABULARY` | — | Hotwords for devices without their own vocabulary |
| `WHUB_TYPING_WPM` | `40` | Your typing speed, for the time saved figure |
| `WHUB_TRUSTED_PROXIES` | `127.0.0.1` | Proxies whose `X-Forwarded-For` is trusted (env/CLI only) |
| `WHUB_CLEANUP_ENABLED` | `false` | Run the text cleanup pass |
| `WHUB_CLEANUP_PROVIDER` | `local` | `local` or `api` |
| `WHUB_CLEANUP_BASE_URL` | provider default | OpenAI-compatible base URL |
| `WHUB_CLEANUP_MODEL` | provider default | Chat model id |
| `WHUB_CLEANUP_API_KEY` | — | Bearer token for the cleanup endpoint |
| `WHUB_CLEANUP_HEADERS` | — | JSON list of `{"name": ..., "value": ...}` headers |
| `WHUB_CLEANUP_TIMEOUT_SECONDS` | `20` | Cleanup request timeout |
| `WHUB_CLEANUP_REASONING_EFFORT` | `off` | How hard the cleanup model thinks: `off` (ask it not to think), `default` (send nothing), `low`, `medium` or `high` |
| `WHUB_CLEANUP_PROMPT` | light cleanup | System prompt for the cleanup pass |
| `WHUB_CLEANUP_PROFILES` | one `prompt` profile | Cleanup profiles as a JSON list of `{"name", "prompt"}` |
| `WHUB_LANG_CONFIDENCE` | `0.5` | Threshold for re-decoding ambiguous clips as English |
| `WHUB_HONOR_CLIENT_LANGUAGE` | `false` | Use the client's `language` hint |
| `WHUB_PUBLIC_URL` | request URL | Base URL used in pairing links |
| `WHUB_HTTPS_URL` | — | Recommended HTTPS URL for clients |
| `WHUB_PRELOAD` | `true` | Load models at startup |

## Privacy

- Audio is decoded in memory and never written to disk. The container mounts
  `/tmp` as tmpfs as extra protection.
- Only transcript text and basic metadata (device, language, duration) are
  stored, in a local SQLite file with mode 0600.
- Logs never include transcript text.
- Settings → Data can export all history as JSON/CSV or delete it entirely.
- No cloud account or external service is used unless you enable Parakeet, text
  cleanup or a forwarding destination.

## Optional Parakeet Ultra

`uv sync --extra parakeet` installs Moondream's Photon runtime together with the
CUDA wheels Whisper needs. For Docker, build with `--build-arg EXTRAS=parakeet`.
When the English engine is set to `parakeet`:

- Settings → Models → **Parakeet model** picks the variant. **Ultra** (default) is
  meant for a GPU. **Redux** (`moondream/parakeet-redux`, 178 MB) is made for CPUs:
  set Device to `cpu` and it uses no GPU memory, for slightly lower accuracy.
- English audio is transcribed by the chosen model. With non-English speech
  enabled, other languages are still handled by Whisper.
- The runtime is **proprietary software** under the M87 Labs licence, not an
  open-source component of this project.
- It sends **usage telemetry** (hostname, GPU information, request counts) to
  `api.moondream.ai`. It never sends audio or transcript text.
- If it fails, the request falls back to Whisper.

If either of those is unacceptable, keep the default `whisper` engine.

## API

```bash
curl -sS http://localhost:8765/v1/audio/transcriptions \
  -H "Authorization: Bearer whk_your_device_key" \
  -F file=@recording.m4a \
  -F model=whisper-1 \
  -F response_format=text
```

`response_format`: `json` (default), `text`, `verbose_json`, `srt`, `vtt`.
Audio longer than `WHUB_MAX_AUDIO_SECONDS` is rejected with `413 audio_too_long`.
Add `stream=true` for server-sent events.

The `json` format is `{"text": …}` plus a few keys OpenAI clients ignore: `id`
(the stored note, or `null`), `raw_text` (the transcript before cleanup; equal to
`text` when cleanup did not run), `cleanup` (`off`, `applied`, `failed` or
`skipped`) and, when a request option could not be honoured, `warnings`.

### Request options

Extra form fields (or query parameters, for clients that only take a URL) on
`/v1/audio/transcriptions` and `/v1/audio/translations`:

| Field | Effect |
| --- | --- |
| `cleanup=off` / `on` | Skip text cleanup, or run it even when it is switched off in Settings (a cleanup model must be set) |
| `cleanup_profile=<name>` | Clean up with a [profile's](#text-cleanup-optional) prompt instead of the main one; implies `cleanup=on` |
| `title=<text>` | Title for the stored note (up to 200 characters) |
| `tags=a, b` | Comma-separated tags for the stored note |
| `star=true` | Star the stored note |
| `save=false` | Keep this transcript out of the history and forwarding (it is still returned) |

Malformed values (`star=maybe`, an invalid tag) are refused with `400` before
any audio is decoded. An unknown profile name is not an error: the request uses
the hub's normal cleanup setting and reports it in `warnings` and the
`X-Whub-Warning` header, so a renamed profile never loses a dictation.

A device can act on its own notes afterwards with JSON requests:
`PATCH /v1/notes/{id}` sets `text`, `title`, `tags` or `starred` (another
device's note answers `404`), and `POST /v1/notes` saves text as a new note
(`{"text", "title", "tags", "starred"}`).

| Endpoint | Purpose |
| --- | --- |
| `POST /v1/audio/transcriptions` | Transcribe (or translate) audio |
| `POST /v1/audio/translations` | Same policy and formats (OpenAI alias) |
| `POST /v1/audio/jobs` | Queue a long recording; `202` with a job id |
| `GET /v1/audio/jobs`, `GET /v1/audio/jobs/{id}` | List jobs, poll status |
| `GET /v1/audio/jobs/{id}/result` | The finished text in any `response_format` |
| `DELETE /v1/audio/jobs/{id}` | Cancel a running job or remove a finished one |
| `WS /v1/realtime` | Live transcription (see [Live dictation](#live-dictation)) |
| `POST /v1/notes`, `PATCH /v1/notes/{id}` | Save text as a note, edit this device's own note |
| `GET /app/` | Whisper Live, the installable live-dictation web app |
| `GET /v1/models`, `GET /api/device/me` | Model list, which device a key belongs to |

`GET /healthz` is unauthenticated and reports the active model and load state
(liveness). `GET /readyz` answers `200` only when a model is loaded and setup is
finished, and `503` otherwise, so Docker and reverse proxies can tell a hub that
can transcribe from one that cannot.
Settings → Setup shows copyable curl and OpenAI SDK examples.

## Development

```bash
uv sync
uv run pytest -q -m "not model"   # unit/API tests
uv run pytest -q -m model         # downloads the tiny model and round-trips audio
uv run whisper-hub                # http://127.0.0.1:8765
```

The architecture and data model are described in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 mekanismvibe.
