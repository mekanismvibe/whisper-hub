from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from whisper_hub.forwarding import SECRET_MASK, markdown_target

from .conftest import FakeEngine, auth, create_and_pair, make_result

FILE = ("a.wav", b"fake", "audio/wav")


@pytest.fixture
def captured(admin: TestClient):
    """Route the forwarder's HTTP client to an in-process mock transport."""
    requests: list[httpx.Request] = []
    responses: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        status = responses.pop(0) if responses else 200
        return httpx.Response(status, json={"ok": True})

    transport = httpx.MockTransport(handler)
    admin.app.state.forwarder.client_factory = lambda: httpx.AsyncClient(transport=transport)
    return requests, responses


def _drain(admin: TestClient) -> None:
    admin.portal.call(admin.app.state.forwarder.drain)


def test_webhook_receives_signed_event(admin: TestClient, fake: FakeEngine, captured):
    requests, _ = captured
    device, key, _ = create_and_pair(admin, "Desk")
    created = admin.post(
        "/api/admin/destinations",
        json={"name": "n8n", "kind": "webhook", "config": {"url": "http://hooks.lan/in", "secret": "s3cret"}},
    )
    assert created.status_code == 200, created.text
    destination = created.json()["destination"]
    assert destination["config"]["secret"] == SECRET_MASK  # never sent back

    fake.push(make_result("Ship it."))
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    _drain(admin)
    assert len(requests) == 1
    request = requests[0]
    body = request.content
    event = json.loads(body)
    assert event["event"] == "transcription.created"
    assert event["transcription"]["text"] == "Ship it."
    assert event["transcription"]["device"]["name"] == "Desk"
    expected = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert request.headers["X-Whub-Signature"] == f"sha256={expected}"

    listed = admin.get("/api/admin/destinations").json()["destinations"][0]
    assert listed["last_status"] == "ok"

    # Re-posting the mask keeps the stored secret.
    admin.patch(
        f"/api/admin/destinations/{destination['id']}",
        json={"config": {"url": "http://hooks.lan/in", "secret": SECRET_MASK}},
    )
    stored = json.loads(admin.app.state.db.get_destination(destination["id"])["config_json"])
    assert stored["secret"] == "s3cret"


def test_destinations_can_be_scoped_to_devices(admin: TestClient, fake: FakeEngine, captured):
    requests, _ = captured
    phone, phone_key, _ = create_and_pair(admin, "Phone")
    _, desk_key, _ = create_and_pair(admin, "Desk")
    admin.post(
        "/api/admin/destinations",
        json={"name": "Phone only", "kind": "webhook", "config": {"url": "http://hooks.lan/p"}, "device_ids": [phone["id"]]},
    )
    fake.push(make_result("From the desk."))
    admin.post("/v1/audio/transcriptions", headers=auth(desk_key), files={"file": FILE})
    fake.push(make_result("From the phone."))
    admin.post("/v1/audio/transcriptions", headers=auth(phone_key), files={"file": FILE})
    _drain(admin)
    assert [json.loads(r.content)["transcription"]["text"] for r in requests] == ["From the phone."]


def test_disabled_destination_and_empty_text_are_skipped(admin: TestClient, fake: FakeEngine, captured):
    requests, _ = captured
    _, key, _ = create_and_pair(admin)
    admin.post(
        "/api/admin/destinations",
        json={"name": "Off", "kind": "webhook", "enabled": False, "config": {"url": "http://hooks.lan/x"}},
    )
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    _drain(admin)
    assert requests == []


def test_failed_delivery_is_recorded(admin: TestClient, fake: FakeEngine, captured, monkeypatch):
    from whisper_hub import forwarding

    monkeypatch.setattr(forwarding, "RETRY_DELAYS", (0.0, 0.0, 0.0))
    requests, responses = captured
    responses.extend([500, 500, 500])
    _, key, _ = create_and_pair(admin)
    admin.post("/api/admin/destinations", json={"name": "Flaky", "kind": "webhook", "config": {"url": "http://hooks.lan/f"}})
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    _drain(admin)
    assert len(requests) == 3  # retried
    destination = admin.get("/api/admin/destinations").json()["destinations"][0]
    assert destination["last_status"] == "error"
    assert destination["last_error"] == "HTTP 500"


def test_ntfy_uses_json_publishing(admin: TestClient, fake: FakeEngine, captured):
    requests, _ = captured
    _, key, _ = create_and_pair(admin, "Café phone")
    admin.post(
        "/api/admin/destinations",
        json={"name": "Phone push", "kind": "ntfy", "config": {"server": "https://ntfy.lan", "topic": "notes", "token": "tk_1"}},
    )
    fake.push(make_result("Remember the keys."))
    admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    _drain(admin)
    request = requests[0]
    assert str(request.url) == "https://ntfy.lan/"
    assert request.headers["Authorization"] == "Bearer tk_1"
    payload = json.loads(request.content)
    assert payload["topic"] == "notes"
    assert payload["message"] == "Remember the keys."
    assert payload["title"] == "Café phone · Whisper Hub"


def test_markdown_daily_and_note_layouts(admin: TestClient, fake: FakeEngine, tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    _, key, _ = create_and_pair(admin, "Pixel")
    admin.post(
        "/api/admin/destinations",
        json={"name": "Daily", "kind": "markdown", "config": {"folder": str(vault), "layout": "daily", "per_device": True}},
    )
    admin.post(
        "/api/admin/destinations",
        json={"name": "Notes", "kind": "markdown", "config": {"folder": str(vault / ".."), "layout": "note"}},
    )
    for text in ("First thought.", "Second thought."):
        fake.push(make_result(text))
        admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    _drain(admin)
    daily = list((vault / "Pixel").glob("*.md"))
    assert len(daily) == 1
    content = daily[0].read_text()
    assert content.startswith("# ")
    assert "· Pixel" in content and "First thought." in content and "Second thought." in content
    notes = sorted(path.name for path in tmp_path.glob("*.md"))
    assert len(notes) == 2 and any("First thought" in name for name in notes)


def test_markdown_target_is_safe():
    path, _, _ = markdown_target(
        {"folder": "/srv/notes", "layout": "note", "per_device": True},
        {"transcription": {"created_at": "2026-12-05T10:00:00.000000Z", "text": "../../etc/passwd now", "title": None,
                           "tags": [], "device": {"name": "../evil"}, "id": 1}},
    )
    assert str(path).startswith("/srv/notes/")
    assert ".." not in path.relative_to("/srv/notes").as_posix()


def test_destination_validation(admin: TestClient, tmp_path: Path):
    bad = [
        {"name": "", "kind": "webhook", "config": {"url": "http://x"}},
        {"name": "x", "kind": "email", "config": {}},
        {"name": "x", "kind": "webhook", "config": {"url": "ftp://x"}},
        {"name": "x", "kind": "ntfy", "config": {"topic": "bad topic!"}},
        {"name": "x", "kind": "markdown", "config": {"folder": "relative/path"}},
        {"name": "x", "kind": "markdown", "config": {"folder": str(tmp_path / "missing")}},
        {"name": "x", "kind": "webhook", "config": {"url": "http://x"}, "device_ids": [99999]},
        {"name": "x", "kind": "webhook", "config": {"url": "http://x"}, "device_ids": []},
    ]
    for payload in bad:
        response = admin.post("/api/admin/destinations", json=payload)
        assert response.status_code == 400, payload


def test_test_button_and_delete(admin: TestClient, captured, tmp_path: Path):
    requests, _ = captured
    created = admin.post("/api/admin/destinations", json={"name": "Hook", "kind": "webhook", "config": {"url": "http://hooks.lan/t"}}).json()
    result = admin.post(f"/api/admin/destinations/{created['destination']['id']}/test").json()
    assert result["ok"] is True
    assert json.loads(requests[0].content)["transcription"]["text"].startswith("This is a test")
    vault = tmp_path / "vault"
    vault.mkdir()
    folder = admin.post("/api/admin/destinations", json={"name": "Vault", "kind": "markdown", "config": {"folder": str(vault)}}).json()
    assert admin.post(f"/api/admin/destinations/{folder['destination']['id']}/test").json()["ok"] is True
    assert list(vault.iterdir()) == []  # the probe file is cleaned up
    assert admin.delete(f"/api/admin/destinations/{created['destination']['id']}").json() == {"ok": True}
    assert len(admin.get("/api/admin/destinations").json()["destinations"]) == 1


def test_destinations_need_admin(client: TestClient):
    assert client.get("/api/admin/destinations").status_code == 401


def test_changing_the_type_clears_the_old_delivery_status(admin: TestClient, captured, tmp_path: Path):
    requests, responses = captured
    responses.append(500)
    created = admin.post("/api/admin/destinations", json={"name": "Hook", "kind": "webhook", "config": {"url": "http://hooks.lan/x"}}).json()
    destination_id = created["destination"]["id"]
    admin.post(f"/api/admin/destinations/{destination_id}/test")
    assert admin.get("/api/admin/destinations").json()["destinations"][0]["last_status"] == "error"

    vault = tmp_path / "vault"
    vault.mkdir()
    updated = admin.patch(
        f"/api/admin/destinations/{destination_id}",
        json={"kind": "markdown", "config": {"folder": str(vault), "layout": "daily"}},
    ).json()["destination"]
    assert updated["kind"] == "markdown"
    assert updated["config"] == {"folder": str(vault), "layout": "daily", "per_device": False}
    assert updated["last_status"] is None and updated["last_error"] is None
