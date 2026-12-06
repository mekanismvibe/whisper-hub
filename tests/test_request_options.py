"""Per-request options (cleanup, profiles, note fields, save) and device notes."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from whisper_hub.config import DEFAULT_PROMPT_PROFILE
from whisper_hub.settings import SettingsError

from .conftest import ADMIN_PASSWORD, auth, create_and_pair
from .test_improvements import _StubResponse, post_audio, stub_http  # noqa: F401  (fixture)

CLEANUP = {
    "cleanup_model": "llama3.2",
    "cleanup_base_url": "http://127.0.0.1:11434/v1",
}


def _client(client_factory, **overrides: Any) -> tuple[TestClient, str]:
    client, _, _ = client_factory(**overrides)
    assert client.post("/api/login", json={"password": ADMIN_PASSWORD}).status_code == 200
    _, key, _ = create_and_pair(client)
    return client, key


def _system_prompt(stub) -> str:
    return stub.calls[-1]["json"]["messages"][0]["content"]


# ------------------------------------------------------------------ JSON response


def test_json_response_carries_id_and_raw_text(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=True, **CLEANUP)
    body = post_audio(client, key).json()
    assert body["text"] == "The meeting is at three."
    assert body["raw_text"] == "Hello world."
    assert body["cleanup"] == "applied"
    assert isinstance(body["id"], int)
    assert "warnings" not in body


def test_raw_text_equals_text_without_cleanup(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    body = post_audio(admin, key).json()
    assert body["raw_text"] == body["text"] == "Hello world."
    assert body["cleanup"] == "off"


# ------------------------------------------------------------------ cleanup choices


def test_cleanup_off_skips_cleanup(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=True, **CLEANUP)
    response = post_audio(client, key, {"cleanup": "off"})
    assert response.json()["text"] == "Hello world."
    assert stub_http.calls == []
    assert "X-Whub-Cleanup" not in response.headers


def test_cleanup_on_runs_when_switched_off_in_settings(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=False, **CLEANUP)
    response = post_audio(client, key, {"cleanup": "on"})
    assert response.json()["text"] == "The meeting is at three."
    assert len(stub_http.calls) == 1


def test_cleanup_on_without_a_model_warns_and_keeps_the_text(client_factory, stub_http):
    client, key = _client(client_factory)
    response = post_audio(client, key, {"cleanup": "on"})
    body = response.json()
    assert body["text"] == "Hello world."
    assert body["warnings"] and "not set up" in body["warnings"][0]
    assert response.headers["X-Whub-Warning"] == "cleanup_not_configured"
    assert stub_http.calls == []


def test_profile_uses_its_own_prompt(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=False, **CLEANUP)
    response = post_audio(client, key, {"cleanup_profile": "prompt"})
    assert response.status_code == 200, response.text
    assert _system_prompt(stub_http) == DEFAULT_PROMPT_PROFILE
    assert response.json()["text"] == "The meeting is at three."


def test_profile_from_the_query_string(client_factory, stub_http):
    client, key = _client(client_factory, **CLEANUP)
    response = client.post(
        "/v1/audio/transcriptions?cleanup_profile=PROMPT",
        headers=auth(key),
        files={"file": ("clip.wav", b"audio", "audio/wav")},
    )
    assert response.status_code == 200, response.text
    assert _system_prompt(stub_http) == DEFAULT_PROMPT_PROFILE


def test_unknown_profile_falls_back_with_a_warning(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=True, **CLEANUP)
    response = post_audio(client, key, {"cleanup_profile": "nope"})
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "The meeting is at three."
    assert "Unknown cleanup profile" in body["warnings"][0]
    assert response.headers["X-Whub-Warning"] == "unknown_cleanup_profile"
    assert _system_prompt(stub_http) != DEFAULT_PROMPT_PROFILE


def test_cleanup_off_beats_a_profile(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=True, **CLEANUP)
    response = post_audio(client, key, {"cleanup": "off", "cleanup_profile": "prompt"})
    assert response.json()["text"] == "Hello world."
    assert stub_http.calls == []


# ------------------------------------------------------------------ note fields and save


def test_title_tags_and_star_are_stored(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    body = post_audio(admin, key, {"title": "  Shopping   list ", "tags": "home, #errands", "star": "true"}).json()
    entry = admin.get(f"/api/admin/transcriptions/{body['id']}").json()
    assert entry["title"] == "Shopping list"
    assert sorted(entry["tags"]) == ["errands", "home"]
    assert entry["starred"]


def test_save_false_keeps_it_out_of_history(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    response = post_audio(admin, key, {"save": "false"})
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "Hello world."
    assert body["id"] is None
    assert "X-Whub-Transcription-Id" not in response.headers
    assert admin.get("/api/admin/transcriptions").json()["items"] == []


@pytest.mark.parametrize(
    "fields",
    [{"star": "maybe"}, {"save": "nah"}, {"cleanup": "sometimes"}, {"tags": "bad*tag"}, {"title": "x" * 201}],
)
def test_malformed_options_are_refused_before_decoding(admin: TestClient, fake, fields):
    _, key, _ = create_and_pair(admin)
    response = post_audio(admin, key, fields)
    assert response.status_code == 400
    assert fake.calls == []


def test_text_format_ignores_the_extras(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    response = post_audio(admin, key, {"response_format": "text", "title": "T"})
    assert response.text == "Hello world."


# ------------------------------------------------------------------ device notes


def test_device_can_star_and_title_its_own_note(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    note_id = post_audio(admin, key).json()["id"]
    response = admin.patch(
        f"/v1/notes/{note_id}", headers=auth(key), json={"title": "Idea", "starred": "true", "tags": "a,b"}
    )
    assert response.status_code == 200, response.text
    note = response.json()
    assert note["title"] == "Idea" and note["starred"] is True and note["tags"] == ["a", "b"]


def test_device_can_revert_to_the_raw_text(client_factory, stub_http):
    client, key = _client(client_factory, cleanup_enabled=True, **CLEANUP)
    body = post_audio(client, key).json()
    note = client.patch(f"/v1/notes/{body['id']}", headers=auth(key), json={"text": body["raw_text"]}).json()
    assert note["text"] == "Hello world."
    assert note["raw_text"] == "Hello world."


def test_device_cannot_touch_another_devices_note(admin: TestClient):
    _, key_a, _ = create_and_pair(admin, name="A")
    _, key_b, _ = create_and_pair(admin, name="B")
    note_id = post_audio(admin, key_a).json()["id"]
    response = admin.patch(f"/v1/notes/{note_id}", headers=auth(key_b), json={"title": "mine"})
    assert response.status_code == 404
    assert admin.patch(f"/v1/notes/{note_id}", json={"title": "x"}).status_code == 401


def test_device_can_save_text_as_a_note(admin: TestClient):
    _, key, _ = create_and_pair(admin)
    response = admin.post(
        "/v1/notes", headers=auth(key), json={"text": "Buy oat milk", "title": "Shopping", "starred": True}
    )
    assert response.status_code == 200, response.text
    note = response.json()
    assert note["text"] == "Buy oat milk" and note["title"] == "Shopping" and note["starred"]
    entry = admin.get(f"/api/admin/transcriptions/{note['id']}").json()
    assert entry["endpoint"] == "note"
    assert entry["processing_ms"] is None
    assert admin.post("/v1/notes", headers=auth(key), json={"title": "no text"}).status_code == 400


# ------------------------------------------------------------------ profile settings


def test_profiles_round_trip_through_settings(admin: TestClient):
    payload = admin.get("/api/admin/settings").json()
    assert [p["name"] for p in payload["values"]["cleanup_profiles"]] == ["prompt"]
    assert payload["cleanup_defaults"]["profiles"][0]["name"] == "prompt"
    response = admin.post(
        "/api/admin/settings",
        json={"cleanup_profiles": [{"name": "Email", "prompt": "Write it as an email."}]},
    )
    assert response.status_code == 200, response.text
    values = admin.get("/api/admin/settings").json()["values"]
    assert values["cleanup_profiles"] == [{"name": "email", "prompt": "Write it as an email."}]


@pytest.mark.parametrize(
    "profiles",
    [
        [{"name": "has space", "prompt": "x"}],
        [{"name": "default", "prompt": "x"}],
        [{"name": "a", "prompt": "x"}, {"name": "A", "prompt": "y"}],
        [{"name": "a", "prompt": ""}],
        [{"name": f"p{i}", "prompt": "x"} for i in range(11)],
    ],
)
def test_invalid_profiles_are_refused(admin: TestClient, profiles):
    response = admin.post("/api/admin/settings", json={"cleanup_profiles": profiles})
    assert response.status_code == 400, response.text


def test_validate_values_normalizes_profile_names():
    from whisper_hub.settings import normalize_profiles

    assert normalize_profiles([{"name": " Notes ", "prompt": " p "}]) == '[{"name":"notes","prompt":"p"}]'
    with pytest.raises(SettingsError):
        normalize_profiles("not json")
