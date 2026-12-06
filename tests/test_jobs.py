from __future__ import annotations

import threading
import time

from fastapi.testclient import TestClient

from whisper_hub.errors import DecodeError

from .conftest import FakeEngine, auth, create_and_pair, make_result

FILE = ("long.m4a", b"fake-audio-bytes", "audio/mp4")


def wait_for(client: TestClient, path: str, headers: dict[str, str] | None = None, status: str = "done") -> dict:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        payload = client.get(path, headers=headers or {}).json()
        if payload.get("status") == status:
            return payload
        time.sleep(0.02)
    raise AssertionError(f"job did not reach {status}: {payload}")


def test_job_lifecycle_and_result_formats(admin: TestClient, fake: FakeEngine):
    device, key, _ = create_and_pair(admin)
    fake.default = make_result("A long meeting.", duration=42.0)
    created = admin.post("/v1/audio/jobs", headers=auth(key), files={"file": FILE})
    assert created.status_code == 202, created.text
    job = created.json()
    assert job["object"] == "audio.transcription.job"
    assert job["status"] in {"queued", "running", "done"}
    assert job["filename"] == "long.m4a"

    done = wait_for(admin, f"/v1/audio/jobs/{job['id']}", auth(key))
    assert done["text"] == "A long meeting."
    assert done["progress"] == 1.0
    assert done["transcription_id"]
    # Timestamps are kept for subtitle formats.
    assert fake.calls[-1]["without_timestamps"] is False

    srt = admin.get(f"/v1/audio/jobs/{job['id']}/result?response_format=srt", headers=auth(key))
    assert srt.status_code == 200
    assert "A long meeting." in srt.text and "-->" in srt.text
    text = admin.get(f"/v1/audio/jobs/{job['id']}/result?response_format=text", headers=auth(key))
    assert text.text == "A long meeting."

    # The transcript lands in the shared history like any other.
    history = admin.get("/api/admin/transcriptions").json()["items"]
    assert history[0]["endpoint"] == "job" and history[0]["device_id"] == device["id"]

    listed = admin.get("/v1/audio/jobs", headers=auth(key)).json()["data"]
    assert [item["id"] for item in listed] == [job["id"]]
    assert admin.get("/api/admin/jobs").json()["jobs"][0]["id"] == job["id"]

    deleted = admin.delete(f"/v1/audio/jobs/{job['id']}", headers=auth(key))
    assert deleted.json() == {"id": job["id"], "deleted": True}
    assert admin.get(f"/v1/audio/jobs/{job['id']}", headers=auth(key)).status_code == 404


def test_jobs_are_private_to_their_device(admin: TestClient):
    _, first_key, _ = create_and_pair(admin, "First")
    _, second_key, _ = create_and_pair(admin, "Second")
    job = admin.post("/v1/audio/jobs", headers=auth(first_key), files={"file": FILE}).json()
    assert admin.get(f"/v1/audio/jobs/{job['id']}", headers=auth(second_key)).status_code == 404
    assert admin.delete(f"/v1/audio/jobs/{job['id']}", headers=auth(second_key)).status_code == 404
    assert admin.get("/v1/audio/jobs", headers=auth(second_key)).json()["data"] == []


def test_failed_job_reports_error(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    fake.push(DecodeError("bad"))
    job = admin.post("/v1/audio/jobs", headers=auth(key), files={"file": FILE}).json()
    failed = wait_for(admin, f"/v1/audio/jobs/{job['id']}", auth(key), status="failed")
    assert failed["error"] == "Could not decode the uploaded audio."
    result = admin.get(f"/v1/audio/jobs/{job['id']}/result", headers=auth(key))
    assert result.status_code == 409


def test_running_job_can_be_cancelled(admin: TestClient, fake: FakeEngine):
    _, key, _ = create_and_pair(admin)
    started = threading.Event()
    release = threading.Event()

    def slow(data, prompt, language):
        started.set()
        release.wait(5)
        return make_result("never", duration=60.0)

    fake.push(slow)
    original = fake.transcribe_bytes

    def with_segments(data, **kwargs):
        on_segment = kwargs.get("on_segment")
        result = original(data, **{k: v for k, v in kwargs.items() if k != "on_segment"})
        if on_segment is not None:
            on_segment({"id": 0, "start": 0.0, "end": 1.0, "text": " never"})
        return result

    fake.transcribe_bytes = with_segments  # type: ignore[method-assign]
    job = admin.post("/v1/audio/jobs", headers=auth(key), files={"file": FILE}).json()
    assert started.wait(5)
    cancelled = admin.delete(f"/v1/audio/jobs/{job['id']}", headers=auth(key))
    assert cancelled.json()["cancelled"] is True
    release.set()
    final = wait_for(admin, f"/v1/audio/jobs/{job['id']}", auth(key), status="cancelled")
    assert final["status"] == "cancelled"
    assert admin.get("/api/admin/transcriptions").json()["items"] == []


def test_dashboard_can_queue_a_job(admin: TestClient, fake: FakeEngine):
    fake.default = make_result("From the dashboard.")
    created = admin.post("/api/admin/jobs", files={"file": FILE})
    assert created.status_code == 202, created.text
    job = created.json()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        jobs = admin.get("/api/admin/jobs").json()["jobs"]
        if jobs[0]["status"] == "done":
            break
        time.sleep(0.02)
    assert jobs[0]["id"] == job["id"] and jobs[0]["text"] == "From the dashboard."
    assert jobs[0]["device"]["name"] == "Web dashboard"


def test_unfinished_jobs_fail_after_restart(client_factory):
    client, _, config = client_factory()
    db = client.app.state.db
    web = client.app.state.web_device_id
    db.create_job("job_lost", device_id=web, filename="x", size_bytes=1, duration_s=None, params_json="{}")
    client.__exit__(None, None, None)
    from whisper_hub.app import create_app

    restarted = TestClient(create_app(config, engine=FakeEngine()))
    with restarted:
        job = restarted.app.state.db.get_job("job_lost")
        assert job["status"] == "failed"
        assert "restarted" in job["error"]


def test_job_queue_limit(admin: TestClient, monkeypatch):
    from whisper_hub import jobs

    _, key, _ = create_and_pair(admin)
    monkeypatch.setattr(jobs, "MAX_QUEUED_BYTES", 4)
    response = admin.post("/v1/audio/jobs", headers=auth(key), files={"file": FILE})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "queue_full"


def test_jobs_need_a_device_key(client: TestClient):
    assert client.post("/v1/audio/jobs", files={"file": FILE}).status_code == 401
    assert client.get("/api/admin/jobs").status_code == 401
