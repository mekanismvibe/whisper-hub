from __future__ import annotations

import json

from fastapi.testclient import TestClient


def test_guides_match_researched_clients(admin: TestClient):
    body = admin.get("/api/admin/setup").json()
    kinds = {kind["kind"]: kind for kind in body["kinds"]}

    assert "Shortcuts" in kinds["iphone"]["title"]
    assert "OpenWhispr" in kinds["iphone"]["client"]
    iphone_text = json.dumps(kinds["iphone"])
    assert "VivaDicta" in iphone_text
    assert "Record Audio" in iphone_text
    assert "whisper-1" in iphone_text

    assert "OpenWhispr" in kinds["mac"]["title"]
    mac_text = json.dumps(kinds["mac"])
    assert "VoiceInk" in mac_text
    assert "connection test" in mac_text

    for kind in ("windows", "linux"):
        assert "OpenWhispr" in kinds[kind]["title"]
        assert "Whispering" in kinds[kind]["client"]

    android_steps = " ".join(kinds["android"]["steps"])
    assert "Dictate" in kinds["android"]["title"]
    assert "trailing `/v1/`" in android_steps or "trailing /v1/" in android_steps
    assert "auto-detect" in android_steps
    assert "/v1/models" in android_steps

    generic = json.dumps(kinds["other"])
    assert "curl" not in generic.lower()  # the curl block is separate
    assert body["curl"].startswith("curl ")
    assert "OpenAI" in body["sdk_snippet"]
    assert "whisper-1" in body["sdk_snippet"]

    # Do not recommend clients the research could not verify.
    everything = json.dumps(body)
    for unverified in ("Spokenly", "MacWhisper", "Tasker", "AutoVoice"):
        assert unverified not in everything


def test_apple_shortcuts_check_the_hub_before_recording(admin: TestClient):
    body = admin.get("/api/admin/setup").json()
    kinds = {kind["kind"]: kind for kind in body["kinds"]}
    mac_shortcuts = next(
        item for item in kinds["mac"]["alternatives"] if item["title"] == "macOS Shortcuts"
    )

    for guide in (kinds["iphone"], mac_shortcuts):
        steps = guide["steps"]
        health = next(i for i, step in enumerate(steps) if "/healthz" in step)
        record = next(i for i, step in enumerate(steps) if "Record Audio" in step)
        assert health < record  # the check runs before anything is recorded
        text = " ".join(steps)
        assert '"ok":true' in text  # matches GET /healthz byte for byte
        assert "Stop This Shortcut" in text
        assert "/readyz" in text  # explained as the wrong probe while idle-unloaded


def test_setup_payload_has_three_copyable_values_and_model():
    from whisper_hub.guides import setup_payload

    payload = setup_payload(
        "http://hub.lan:8765",
        "whk_test",
        "Phone",
        "iphone",
        "large-v3",
        "https://hub.example.com",
    )
    assert payload["api_base"] == "https://hub.example.com/v1/"
    assert payload["endpoint"] == "https://hub.example.com/v1/audio/transcriptions"
    assert payload["lan_url"] == "http://hub.lan:8765"
    assert payload["model"] == "whisper-1"
    assert payload["server_model"] == "large-v3"
    assert [item["value"] for item in payload["values"]] == [
        "https://hub.example.com/v1/",
        "https://hub.example.com/v1/audio/transcriptions",
        "whk_test",
        "whisper-1",
    ]
    assert payload["guide"]["alternatives"]
    assert "https://hub.example.com/healthz" in payload["guide"]["steps"][1]


def test_apple_shortcuts_keep_a_basic_guide_with_optional_addons(admin: TestClient):
    body = admin.get("/api/admin/setup").json()
    kinds = {kind["kind"]: kind for kind in body["kinds"]}
    iphone = kinds["iphone"]
    basic = " ".join(iphone["steps"])
    # The basic shortcut stays basic: the extras live in their own sections.
    assert "Normal" in basic
    assert "Choose from Menu" not in basic and "cleanup_profile" not in basic
    titles = [addon["title"] for addon in iphone["addons"]]
    assert any("Live text" in title for title in titles)
    assert any("Modes" in title for title in titles)
    assert any("After-transcript menu" in title for title in titles)
    addons = json.dumps(iphone["addons"])
    assert "/app/" in addons
    assert "cleanup_profile" in addons and "save" in addons
    assert "/v1/notes/" in addons and "raw_text" in addons
    mac_shortcuts = next(alt for alt in kinds["mac"]["alternatives"] if "Shortcuts" in alt["title"])
    assert len(mac_shortcuts["addons"]) == len(iphone["addons"])
    # Guides for other clients have no extras.
    assert kinds["android"]["addons"] == []


def test_pairing_page_shows_the_addons_collapsed(admin: TestClient):
    response = admin.post("/api/admin/devices", json={"name": "Phone", "kind": "iphone"})
    code = response.json()["pairing"]["code"]
    page = admin.post(f"/pair/{code}")
    assert page.status_code == 200
    assert "Add more (optional)" in page.text
    assert '<details class="details addon">' in page.text
