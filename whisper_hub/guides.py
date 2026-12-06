"""Client setup instructions, kept as data so they are easy to refine.

Placeholders available in steps: ``{base_url}`` (recommended server root),
``{api_base}`` (``.../v1/``), ``{sdk_base}`` (``.../v1``), ``{endpoint}`` (full
transcription URL), ``{api_key}``, ``{model}`` and ``{device_name}``.
"""

from __future__ import annotations

from typing import Any

KIND_LABELS = {
    "iphone": "iPhone",
    "ipad": "iPad",
    "mac": "Mac",
    "windows": "Windows",
    "linux": "Linux",
    "android": "Android",
    "web": "Web browser",
    "other": "Other device",
}

IOS_STEPS = [
    "Open **Shortcuts**, create a shortcut, and name it “Dictate to Whisper Hub”.",
    "Add **Get Contents of URL**. URL: `{base_url}/healthz`, Method **GET**. No header: "
    "`/healthz` needs no key.",
    "Add **If** — **Contents of URL** **contains** `\"ok\":true`, and put the rest of these "
    "steps inside the If branch.",
    "Add **Record Audio** and keep its **Audio Quality** on **Normal**: it uploads about a tenth "
    "of the data of Very High and transcribes the same. The first run asks for microphone "
    "permission.",
    "Add **Get Contents of URL**. URL: `{endpoint}`. Tap **Show More**, set Method to **POST** "
    "and Request Body to **Form**.",
    "Add form fields: `file` = **Recorded Audio** (type File), `model` = `{model}`, "
    "`response_format` = `text`.",
    "Add a Header: `Authorization` = `Bearer {api_key}`.",
    "Add **Get Text from Input**, then **Copy to Clipboard**, then **Show Notification**.",
    "In the If’s **Otherwise** branch, add **Show Alert** (“Whisper Hub is down — try again "
    "later”) and **Stop This Shortcut**, then **End If**.",
    "The first run asks permission to connect to the LAN address; allow it. Plain HTTP on the "
    "LAN works.",
    "Trigger it from the Action Button, Back Tap, the Home Screen, a widget, or Siri.",
    "The health check reads the body instead of relying on the request failing: a reverse proxy "
    "such as Caddy in front of a stopped hub still answers with a 502 page, so **Get Contents "
    "of URL** itself succeeds. Use `/healthz` rather than `/readyz` — `/readyz` reports not "
    "ready while the model is idle-unloaded, even though the hub loads it on the next request. "
    "It costs a fraction of a second and cannot catch the hub going down mid-recording.",
]

# The installable web app works the same on every platform.
LIVE_APP = {
    "title": "Whisper Live — app with live text (any device)",
    "steps": [
        "Open `{base_url}/app/` in Safari (iPhone, iPad, Mac), Chrome (Android, desktop) or Edge. "
        "It needs the hub’s HTTPS address: browsers only allow the microphone on secure pages.",
        "The HTTPS certificate must be one this device **trusts**: a public certificate (for "
        "example Let’s Encrypt), or your own CA (such as Caddy’s local CA) installed and trusted "
        "on the device. On iPhone/iPad install the CA profile, then turn it on under **Settings → "
        "General → About → Certificate Trust Settings**. With a certificate warning the browser "
        "will not install the app or keep it working offline.",
        "Install it: iPhone/iPad **Share → Add to Home Screen**; Android Chrome **⋮ → Add to Home "
        "screen / Install app**; desktop Chrome or Edge the install icon in the address bar; Mac "
        "Safari **File → Add to Dock**.",
        "Open the installed app and paste this device’s API key, or a pairing link from **Devices**. "
        "On iPhone and iPad, do this inside the Home Screen app: it keeps its own storage, "
        "separate from Safari.",
        "Text appears as you speak; tap again to finish. The final text is copied and saved to the "
        "history under this device. **Prompt** and **Raw** above the button pick a cleanup mode.",
        "It starts recording as it opens when the browser allows it; otherwise tap the button. It "
        "cannot type into other apps, and on iPhone recording stops when you switch apps.",
    ],
}

# Optional extras on top of the basic shortcut. Each is self-contained, so people add only
# the ones they want.
IOS_ADDONS = [
    {
        "title": "Live text — watch the words appear",
        "summary": "A shortcut only gets text back after you stop recording. For text while you "
        "speak, jump to Whisper Live, the hub’s live-dictation web app.",
        "steps": [
            "Record Audio cannot show text or extra buttons while it records, and the audio only "
            "reaches the hub when you stop, so live text comes from Whisper Live in Safari.",
            "Make a second shortcut named “Live dictation” with one action: **Open URLs** "
            "`{base_url}/app/`. Put it next to the main one: in an Action Button folder, on the "
            "Home Screen or in Control Center.",
            "Or offer it from the main shortcut: add **Choose from Menu** with **Record** and "
            "**Live text** before Record Audio. Move the recording steps under **Record**; under "
            "**Live text** add **Open URLs** `{base_url}/app/` and **Stop This Shortcut**. This "
            "costs one extra tap per dictation.",
            "The first time, paste this device’s API key into Whisper Live. It starts recording "
            "as it opens when Safari allows it; otherwise tap the button. It needs the hub’s "
            "HTTPS address, because Safari only allows the microphone on secure pages.",
            "When you stop, the text is copied and saved to the history like any dictation.",
        ],
    },
    {
        "title": "Modes — prompt, raw, quick note, private",
        "summary": "Extra form fields change what the hub does for one shortcut. Duplicate the "
        "shortcut once per mode and keep the copies in an Action Button folder.",
        "steps": [
            "Add any of these as extra **Text** fields in the upload’s form, next to `file` and "
            "`model`. Other apps and servers ignore them.",
            "`cleanup` = `off` skips text cleanup: your exact words, a little faster. `on` cleans "
            "up even when cleanup is switched off in Settings.",
            "`cleanup_profile` = `prompt` cleans up with the profile made for dictating to an AI. "
            "Profiles are listed and edited in **Settings → Text cleanup**.",
            "`title` = a title, `tags` = `work, ideas` (comma-separated) and `star` = `true` are "
            "set on the saved note.",
            "`save` = `false` keeps this transcript out of the history and forwarding.",
            "Example folder: **Dictate** (no extra fields), **Prompt** (`cleanup_profile` = "
            "`prompt`), **Raw** (`cleanup` = `off`), **Quick note** (`tags` = `note`, `star` = "
            "`true`), **Private** (`save` = `false`).",
        ],
    },
    {
        "title": "After-transcript menu — Copy, Share, Save as note, Without cleanup",
        "summary": "Choose what happens to the text each time instead of always copying it.",
        "steps": [
            "In the upload’s form, change `response_format` to `json`. The hub then answers with "
            "`text`, `id` (the saved note) and `raw_text` (the transcript before cleanup).",
            "Right after the upload, add **Set Variable** `Result` to **Contents of URL**. Remove "
            "**Get Text from Input**, **Copy to Clipboard** and **Show Notification**.",
            "Add **Choose from Menu** with four items: Copy, Share, Save as note, Without cleanup. "
            "Each branch starts with **Get Dictionary Value** from `Result`.",
            "**Copy**: get `text`, then **Copy to Clipboard**.",
            "**Share**: get `text`, then **Share**.",
            "**Save as note**: get `id`, add **Ask for Input** (Text, “Title”), then **Get Contents "
            "of URL** `{base_url}/v1/notes/` followed by the **Dictionary Value**. Method "
            "**PATCH**, Header `Authorization` = `Bearer {api_key}`, Request Body **JSON** with "
            "`title` = **Provided Input** and `starred` = **true** (Boolean). The note gets the "
            "title and a star in the history.",
            "**Without cleanup**: get `raw_text`, then **Copy to Clipboard**. It is instant: the hub "
            "kept the words from before cleanup, so nothing is uploaded again. To change the saved "
            "note too, send **PATCH** to the same notes URL with JSON `text` = that value.",
            "With `save` = `false` there is no saved note and `id` is empty. Save it on demand "
            "instead: **POST** to `{base_url}/v1/notes` with JSON `text`, and optionally `title` "
            "and `starred`.",
        ],
    },
]

IOS_ALTERNATIVES = [
    LIVE_APP,
    {
        "title": "OpenWhispr iOS — BYOK → Custom",
        "steps": [
            "Install **OpenWhispr** and open Settings → Providers → **Bring Your Own Key** → **Custom**.",
            "Server URL: `{api_base}`. Model ID: `{model}`. API key: the key above.",
            "Plain HTTP to a private LAN address is allowed. Dictation inserts text at the cursor "
            "through the OpenWhispr keyboard.",
        ],
    },
    {
        "title": "VivaDicta — custom endpoint",
        "steps": [
            "Install **VivaDicta** and open its transcription settings.",
            "Choose the **custom OpenAI-compatible** service. Endpoint URL: `{endpoint}` "
            "(the full URL). API key: the key above.",
            "VivaDicta allows arbitrary HTTP loads, so the LAN address works. It keeps its own "
            "notes and search on-device.",
        ],
    },
]

MAC_STEPS = [
    "Install **OpenWhispr** and open Settings → Transcription → **Custom provider**.",
    "Server URL: `{api_base}`. Model ID: `{model}`. API key: the key above.",
    "Plain HTTP to a private LAN address is allowed. Pick a global shortcut; OpenWhispr "
    "auto-pastes the result.",
]

MAC_ALTERNATIVES = [
    LIVE_APP,
    {
        "title": "VoiceInk — full endpoint",
        "steps": [
            "Install **VoiceInk** and add a custom OpenAI-compatible model.",
            "API Endpoint: `{endpoint}` (the full URL). API Key: the key above. Model Name: `{model}`.",
            "VoiceInk’s connection test rejects plain HTTP on a LAN address. Use the HTTPS URL if "
            "the setup page shows one; otherwise saving still works and transcription can proceed "
            "even though the test reports a scheme error.",
            "VoiceInk’s global shortcut and auto-paste make it the best native macOS option.",
        ],
    },
    {"title": "macOS Shortcuts", "steps": IOS_STEPS, "addons": IOS_ADDONS},
]

WINDOWS_STEPS = [
    "Install **OpenWhispr** and open Settings → Transcription → **Custom provider**.",
    "Server URL: `{api_base}`. Model ID: `{model}`. API key: the key above.",
    "Plain HTTP on a private LAN is allowed. OpenWhispr auto-pastes on Windows.",
]

WINDOWS_ALTERNATIVES = [
    LIVE_APP,
    {
        "title": "Whispering — copy only",
        "steps": [
            "Install **Whispering** and add a custom OpenAI connection.",
            "Base URL: `{api_base}`. API key: the key above. It may call `/v1/models` when adding "
            "the connection.",
            "Whispering has no auto-paste; use its Copy button to move text out.",
        ],
    }
]

LINUX_STEPS = [
    "Install **OpenWhispr** for Linux and open Settings → Transcription → **Custom provider**.",
    "Server URL: `{api_base}`. Model ID: `{model}`. API key: the key above.",
    "Plain HTTP on a private LAN is allowed. Auto-paste works on X11; Wayland falls back to the "
    "clipboard.",
]

LINUX_ALTERNATIVES = WINDOWS_ALTERNATIVES

ANDROID_STEPS = [
    "Install **Dictate** (keyboard) and enable the Dictate keyboard in Android’s language & "
    "input settings.",
    "Open Dictate’s OpenAI-compatible provider settings. Base URL: `{api_base}` — keep the "
    "trailing `/v1/`; Dictate appends `audio/transcriptions` itself.",
    "API key: the key above. Model: `{model}`.",
    "Leave language on **auto-detect**; pinning a language overrides Whisper’s detection.",
    "Dictate calls `GET /v1/models` when it starts recording (“wake up early”). That request is "
    "cheap and never loads the model.",
    "Text is inserted at the cursor by the keyboard. Plain HTTP on the LAN is supported.",
]

WEB_STEPS = [
    "Use the **Record** button in this dashboard’s header.",
    "Browser recording needs a secure origin: `https://` or `http://localhost`. On a plain-HTTP "
    "LAN address the browser blocks the microphone; use the HTTPS URL if your setup has one.",
]

GENERIC_STEPS = [
    "Apps that take a base URL and append `/audio/transcriptions`: use `{api_base}` (the trailing "
    "slash is fine).",
    "Apps that take a complete URL: use `{endpoint}`.",
    "Send the key as `Authorization: Bearer {api_key}` or `X-API-Key`. Model: `{model}` (the server "
    "ignores it and uses its configured model).",
    "Every format is supported: `json` (default), `text`, `verbose_json`, `srt`, `vtt`.",
]

GUIDES: dict[str, dict[str, Any]] = {
    "iphone": {
        "title": "iPhone / iPad — Apple Shortcuts",
        "client": "Shortcuts · Whisper Live · OpenWhispr · VivaDicta",
        "steps": IOS_STEPS,
        "addons": IOS_ADDONS,
        "alternatives": IOS_ALTERNATIVES,
    },
    "ipad": {
        "title": "iPad — Apple Shortcuts",
        "client": "Shortcuts · Whisper Live · OpenWhispr · VivaDicta",
        "steps": IOS_STEPS,
        "addons": IOS_ADDONS,
        "alternatives": IOS_ALTERNATIVES,
    },
    "mac": {
        "title": "Mac — OpenWhispr or VoiceInk",
        "client": "OpenWhispr · VoiceInk · Shortcuts · Whisper Live",
        "steps": MAC_STEPS,
        "alternatives": MAC_ALTERNATIVES,
    },
    "windows": {
        "title": "Windows — OpenWhispr or Whispering",
        "client": "OpenWhispr · Whispering · Whisper Live",
        "steps": WINDOWS_STEPS,
        "alternatives": WINDOWS_ALTERNATIVES,
    },
    "linux": {
        "title": "Linux — OpenWhispr or Whispering",
        "client": "OpenWhispr · Whispering · Whisper Live",
        "steps": LINUX_STEPS,
        "alternatives": LINUX_ALTERNATIVES,
    },
    "android": {
        "title": "Android — Dictate keyboard",
        "client": "Dictate · Whisper Live",
        "steps": ANDROID_STEPS,
        "alternatives": [LIVE_APP],
    },
    "web": {
        "title": "Browser — the Record button",
        "client": "Whisper Hub dashboard · Whisper Live",
        "steps": WEB_STEPS,
        "alternatives": [LIVE_APP],
    },
    "other": {
        "title": "Any OpenAI-compatible client",
        "client": "Generic",
        "steps": GENERIC_STEPS,
        "alternatives": [],
    },
}

ENDPOINTS = [
    {
        "method": "POST",
        "path": "/v1/audio/transcriptions",
        "description": "Transcribe audio. English stays English; other languages are translated to English.",
    },
    {
        "method": "POST",
        "path": "/v1/audio/translations",
        "description": "Same policy and formats as transcriptions (OpenAI-compatible alias).",
    },
    {
        "method": "POST",
        "path": "/v1/audio/transcriptions  stream=true",
        "description": "Server-sent events: transcript.text.delta per segment, then transcript.text.done.",
    },
    {
        "method": "WS",
        "path": "/v1/realtime?sample_rate=16000",
        "description": "Live transcription: send PCM16 audio, get partial and committed text "
        "(OpenAI Realtime event names).",
    },
    {
        "method": "POST",
        "path": "/v1/audio/jobs",
        "description": "Background job for long recordings: answers 202 with a job id at once.",
    },
    {
        "method": "GET",
        "path": "/v1/audio/jobs/{id}",
        "description": "Job status and progress; add /result?response_format=srt for the output.",
    },
    {
        "method": "POST",
        "path": "/v1/notes",
        "description": "Save text as a note for this device (JSON: text, title, tags, starred).",
    },
    {
        "method": "PATCH",
        "path": "/v1/notes/{id}",
        "description": "Edit this device’s own note: text, title, tags or starred.",
    },
    {"method": "GET", "path": "/v1/models", "description": "Model list for clients that probe it."},
    {"method": "GET", "path": "/api/device/me", "description": "Shows which device the key belongs to."},
    {"method": "GET", "path": "/healthz", "description": "Unauthenticated health and model status."},
    {"method": "GET", "path": "/app/", "description": "Whisper Live, the installable live-dictation web app."},
]

MODEL_NAME = "whisper-1"


def _join(base: str, suffix: str) -> str:
    return base.rstrip("/") + suffix


def _urls(base_url: str, https_url: str | None) -> dict[str, str]:
    recommended = (https_url or base_url).rstrip("/")
    api_base = _join(recommended, "/v1")
    return {
        "base_url": recommended,
        "lan_url": base_url.rstrip("/"),
        "api_base": api_base + "/",
        "sdk_base": api_base,
        "endpoint": api_base + "/audio/transcriptions",
    }


def _format(value: str, context: dict[str, str]) -> str:
    for key, replacement in context.items():
        value = value.replace("{" + key + "}", replacement)
    return value


def _format_steps(steps: list[str], context: dict[str, str]) -> list[str]:
    return [_format(step, context) for step in steps]


def _addons_payload(addons: list[dict[str, Any]], context: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "title": addon["title"],
            "summary": _format(addon.get("summary", ""), context),
            "steps": _format_steps(addon["steps"], context),
        }
        for addon in addons
    ]


def _guide_payload(guide: dict[str, Any], context: dict[str, str]) -> dict[str, Any]:
    return {
        "title": guide["title"],
        "client": guide["client"],
        "steps": _format_steps(guide["steps"], context),
        "addons": _addons_payload(guide.get("addons", []), context),
        "alternatives": [
            {
                "title": alternative["title"],
                "steps": _format_steps(alternative["steps"], context),
                "addons": _addons_payload(alternative.get("addons", []), context),
            }
            for alternative in guide.get("alternatives", [])
        ],
    }


def _curl(endpoint: str, api_key: str) -> str:
    return (
        f"curl -sS {endpoint} \\\n"
        f'  -H "Authorization: Bearer {api_key}" \\\n'
        "  -F file=@recording.m4a \\\n"
        f"  -F model={MODEL_NAME} \\\n"
        "  -F response_format=text"
    )


def _sdk(api_base: str, api_key: str) -> str:
    return (
        "from openai import OpenAI\n\n"
        "client = OpenAI(\n"
        f'    base_url="{api_base}",\n'
        f'    api_key="{api_key}",\n'
        ")\n"
        'with open("recording.m4a", "rb") as audio:\n'
        "    result = client.audio.transcriptions.create(\n"
        f'        model="{MODEL_NAME}",\n'
        "        file=audio,\n"
        "    )\n"
        "print(result.text)"
    )


def setup_payload(
    base_url: str,
    api_key: str,
    device_name: str,
    kind: str,
    model: str,
    https_url: str | None = None,
) -> dict[str, Any]:
    urls = _urls(base_url, https_url)
    context = {
        **urls,
        "api_key": api_key,
        "model": MODEL_NAME,
        "device_name": device_name,
    }
    guide = GUIDES.get(kind, GUIDES["other"])
    return {
        "device_name": device_name,
        "kind": kind,
        "kind_label": KIND_LABELS.get(kind, "Other device"),
        **urls,
        "https_url": https_url,
        "api_key": api_key,
        "model": MODEL_NAME,
        "server_model": model,
        "values": [
            {
                "label": "Base URL — for apps that append /audio/transcriptions",
                "value": urls["api_base"],
            },
            {
                "label": "Full endpoint — for apps that take a complete URL",
                "value": urls["endpoint"],
            },
            {"label": "API key", "value": api_key, "secret": True},
            {"label": "Model (required by some clients)", "value": MODEL_NAME},
        ],
        "guide": _guide_payload(guide, context),
        "generic": _guide_payload(GUIDES["other"], context),
        "curl": _curl(urls["endpoint"], api_key),
        "sdk_snippet": _sdk(urls["sdk_base"], api_key),
    }


def guides_for_setup(base_url: str, model: str, https_url: str | None = None) -> dict[str, Any]:
    """Guide data for the dashboard Setup page (no real key embedded)."""
    urls = _urls(base_url, https_url)
    context = {
        **urls,
        "api_key": "<your device key>",
        "model": MODEL_NAME,
        "device_name": "this device",
    }
    kinds = []
    for kind, guide in GUIDES.items():
        if kind == "ipad":
            continue
        kinds.append({"kind": kind, "label": KIND_LABELS.get(kind, kind), **_guide_payload(guide, context)})
    return {
        **urls,
        "https_url": https_url,
        "model": MODEL_NAME,
        "server_model": model,
        "endpoints": ENDPOINTS,
        "curl": _curl(urls["endpoint"], "<your device key>"),
        "sdk_snippet": _sdk(urls["sdk_base"], "<your device key>"),
        "kinds": kinds,
    }
