from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import FakeEngine, auth, create_and_pair, make_result

FILE = ("a.wav", b"fake", "audio/wav")


def _transcribe(admin: TestClient, fake: FakeEngine, key: str, text: str) -> int:
    fake.push(make_result(text))
    response = admin.post("/v1/audio/transcriptions", headers=auth(key), files={"file": FILE})
    return int(response.headers["X-Whub-Transcription-Id"])


def test_edit_title_star_and_tags(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    row_id = _transcribe(admin, fake, key, "Buy milk tomorow.")
    response = admin.patch(
        f"/api/admin/transcriptions/{row_id}",
        json={"text": "Buy milk tomorrow.", "title": "  Groceries  ", "starred": True, "tags": ["#errands", "Home", "home"]},
    )
    assert response.status_code == 200, response.text
    item = response.json()
    assert item["text"] == "Buy milk tomorrow."
    assert item["raw_text"] == "Buy milk tomorow."  # the original is kept
    assert item["edited_at"]
    assert item["title"] == "Groceries"
    assert item["starred"] is True
    assert item["tags"] == ["errands", "Home"]

    # A second edit keeps the very first original.
    admin.patch(f"/api/admin/transcriptions/{row_id}", json={"text": "Buy oat milk tomorrow."})
    again = admin.get(f"/api/admin/transcriptions/{row_id}").json()
    assert again["raw_text"] == "Buy milk tomorow."

    # Search sees the edited text.
    found = admin.get("/api/admin/transcriptions?q=oat").json()["items"]
    assert [entry["id"] for entry in found] == [row_id]

    tags = admin.get("/api/admin/tags").json()["tags"]
    assert {tag["name"] for tag in tags} == {"errands", "Home"}


def test_filters_by_star_and_tag(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    first = _transcribe(admin, fake, key, "First note.")
    second = _transcribe(admin, fake, key, "Second note.")
    _transcribe(admin, fake, key, "Third note.")
    admin.patch(f"/api/admin/transcriptions/{first}", json={"starred": True})
    admin.patch(f"/api/admin/transcriptions/{second}", json={"tags": ["work"]})
    starred = admin.get("/api/admin/transcriptions?starred=1").json()["items"]
    assert [entry["id"] for entry in starred] == [first]
    tagged = admin.get("/api/admin/transcriptions?tag=WORK").json()["items"]
    assert [entry["id"] for entry in tagged] == [second]
    # Removing the last use of a tag removes the tag.
    admin.patch(f"/api/admin/transcriptions/{second}", json={"tags": []})
    assert admin.get("/api/admin/tags").json()["tags"] == []


def test_invalid_note_edits(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    row_id = _transcribe(admin, fake, key, "Note.")
    assert admin.patch(f"/api/admin/transcriptions/{row_id}", json={"text": "  "}).status_code == 400
    assert admin.patch(f"/api/admin/transcriptions/{row_id}", json={"starred": "yes"}).status_code == 400
    assert admin.patch(f"/api/admin/transcriptions/{row_id}", json={"tags": ["bad,tag!"]}).status_code == 400
    assert admin.patch(f"/api/admin/transcriptions/{row_id}", json={"tags": [f"t{i}" for i in range(25)]}).status_code == 400
    assert admin.patch(f"/api/admin/transcriptions/{row_id}", json={"colour": "red"}).status_code == 400
    assert admin.patch("/api/admin/transcriptions/999999", json={"starred": True}).status_code == 404


def test_markdown_export_with_filters(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin, "Pixel")
    keep = _transcribe(admin, fake, key, "Keep this one.")
    _transcribe(admin, fake, key, "Skip this one.")
    admin.patch(f"/api/admin/transcriptions/{keep}", json={"starred": True, "title": "Idea", "tags": ["ideas"]})
    response = admin.get("/api/admin/export?format=md&starred=1")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    body = response.text
    assert body.startswith("# Whisper Hub notes")
    assert "Keep this one." in body and "Skip this one." not in body
    assert "Pixel — Idea ★" in body
    assert "#ideas" in body
    filtered_json = admin.get("/api/admin/export?format=json&tag=ideas").json()
    assert [entry["text"] for entry in filtered_json] == ["Keep this one."]


def test_deleting_history_removes_tags(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    row_id = _transcribe(admin, fake, key, "Tagged.")
    admin.patch(f"/api/admin/transcriptions/{row_id}", json={"tags": ["x"]})
    admin.delete("/api/admin/history?confirm=DELETE")
    assert admin.get("/api/admin/transcriptions?tag=x").json()["items"] == []
