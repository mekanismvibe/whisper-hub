"""The shared dictionary, bulk history actions and the time saved figure."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from whisper_hub.cleanup import TextCleaner
from whisper_hub.config import Config
from whisper_hub.dictionary import Dictionary

from .conftest import FakeEngine, auth, make_result
from .test_live import pcm, receive_until


def words(*entries: tuple[str, list[str]]) -> Dictionary:
    return Dictionary({"id": i, "word": w, "sounds_like": s} for i, (w, s) in enumerate(entries))


@pytest.mark.parametrize(
    ("entry", "heard", "written"),
    [
        (("TinyASR", []), "We tried tiny ASR, and Tiny-asr.", "We tried TinyASR, and TinyASR."),
        (("Qwen4", []), "Run qwen 4 locally", "Run Qwen4 locally"),
        (("Whisper Hub", []), "the whisperhub is up", "the Whisper Hub is up"),
        (("Claude", ["clawed", "cloud"]), "Ask clawed. Cloud's answer", "Ask Claude. Claude's answer"),
        (("Claude", ["cloud"]), "cloudy clouds", "cloudy clouds"),
        (("kubectl", ["cube control"]), "Kubectl or Cube control", "Kubectl or kubectl"),
        (("C++", ["see plus plus"]), "I like see plus plus.", "I like C++."),
        (("Zoë", ["zoey"]), "Zoey and ZOË", "Zoë and Zoë"),
        (("a.b", []), "axb", "axb"),
    ],
)
def test_dictionary_corrects_text(entry, heard, written):
    assert words(entry).apply(heard) == written


def test_applying_the_dictionary_twice_changes_nothing_more():
    dictionary = words(("Pi Harness", ["pi"]), ("Pi Web", ["pie web"]))
    once = dictionary.apply("the pi and pie web and pi harness")
    assert once == "the Pi Harness and Pi Web and Pi Harness"
    assert dictionary.apply(once) == once


def test_hints_extend_the_vocabulary_and_stay_short():
    assert words().hints("  ") is None
    assert words(("Claude", [])).hints("qwen, ") == "qwen, Claude"
    assert len(words(*((f"word{i:04}" * 8, []) for i in range(100))).hints(None)) <= 1000


@pytest.fixture
def device(paired) -> dict[str, str]:
    return auth(paired[1])


def test_dictionary_crud(admin: TestClient, device):
    assert admin.get("/v1/dictionary").status_code == 401
    entry = admin.post(
        "/v1/dictionary", headers=device, json={"word": " Claude ", "sounds_like": "clawed, CLAWED, claude, "}
    ).json()
    assert (entry["word"], entry["sounds_like"]) == ("Claude", ["clawed"])
    path = f"/v1/dictionary/{entry['id']}"
    # Saving an entry unchanged is not a conflict with itself; taking its spellings is.
    assert admin.patch(path, headers=device, json={"word": "Claude"}).json()["sounds_like"] == ["clawed"]
    for body in ({"word": "CLAUDE"}, {"word": "Clyde", "sounds_like": ["clawed"]}):
        response = admin.post("/v1/dictionary", headers=device, json=body)
        assert response.status_code == 409 and response.json()["error"]["code"] == "word_exists"
    for body in ({}, {"word": " "}, {"word": "?!"}, {"word": "x" * 81}, {"word": "a", "sounds_like": 3}):
        assert admin.post("/v1/dictionary", headers=device, json=body).status_code == 400
    assert [e["word"] for e in admin.get("/v1/dictionary", headers=device).json()["data"]] == ["Claude"]
    spelled = admin.patch(
        path, headers=device, json={"word": "TinyASR", "sounds_like": ["tiny asr", "tiny a s r", "Tiny-A-S-R"]}
    ).json()
    assert spelled["sounds_like"] == ["tiny a s r"]
    assert admin.app.state.dictionary.apply("the tiny A S R model") == "the TinyASR model"
    assert admin.delete(path, headers=device).json()["deleted"] is True
    assert admin.delete(path, headers=device).status_code == 404
    assert admin.patch(path, headers=device, json={"word": "x"}).status_code == 404


def test_dictionary_corrects_uploads_and_subtitles(admin: TestClient, fake: FakeEngine, device):
    admin.post("/v1/dictionary", headers=device, json={"word": "Claude", "sounds_like": ["clawed"]})
    fake.push(make_result("ask clawed"))
    files = {"file": ("a.wav", b"RIFF", "audio/wav")}
    response = admin.post(
        "/v1/audio/transcriptions", headers=device, files=files, data={"response_format": "verbose_json"}
    ).json()
    assert response["text"] == "ask Claude"
    assert response["segments"][0]["text"].strip() == "ask Claude"
    assert fake.calls[-1]["vocabulary"] == "Claude"
    assert admin.get("/api/admin/transcriptions").json()["items"][0]["text"] == "ask Claude"


def test_dictionary_corrects_live_text(admin: TestClient, fake: FakeEngine, device, monkeypatch):
    from whisper_hub import live

    monkeypatch.setattr(live, "speech_spans", live._energy_spans)
    admin.post("/v1/dictionary", headers=device, json={"word": "Claude", "sounds_like": ["clawed"]})
    fake.default = make_result("ask clawed")
    with admin.websocket_connect("/v1/realtime?sample_rate=16000", headers=device) as ws:
        ws.send_bytes(pcm(1.0, 0.3))
        partial = receive_until(ws, "whub.partial")[-1]
        ws.send_json({"type": "whub.finish"})
        done = receive_until(ws, "whub.session.done")[-1]
    assert partial["text"] == done["text"] == "ask Claude"


def test_cleanup_prompt_lists_the_words(monkeypatch):
    import asyncio

    cleaner = TextCleaner(Config(cleanup_enabled=True, cleanup_model="m"))
    prompts: list[str] = []

    async def post(text, *, reasoning, prompt=None):
        prompts.append(prompt)
        return {"choices": [{"message": {"content": text}}]}

    monkeypatch.setattr(cleaner, "_post", post)
    asyncio.run(cleaner.clean("hi", words="Claude, Qwen4"))
    asyncio.run(cleaner.clean("hi"))
    assert prompts[0].endswith("Claude, Qwen4") and prompts[1] == cleaner.prompt


# ------------------------------------------------------------------------ bulk actions


def seed(admin: TestClient, *texts: str, duration: float | None = 1.0) -> list[int]:
    db = admin.app.state.db
    return [
        db.insert_transcription(
            device_id=admin.app.state.web_device_id, text=text, detected_language="en",
            language_probability=None, task="transcribe", audio_duration_s=duration, processing_ms=1,
            model="m", endpoint="web", client_user_agent=None,
        )["id"]
        for text in texts
    ]


def bulk(admin: TestClient, action: str, ids):
    return admin.post("/api/admin/transcriptions/bulk", json={"action": action, "ids": ids})


def test_select_all_reaches_past_one_page_and_follows_the_filters(admin: TestClient):
    ids = seed(admin, *(f"note {'apple' if i % 2 else 'pear'}" for i in range(1201)))
    assert admin.get("/api/admin/transcriptions/ids").json()["ids"] == ids[::-1]
    apples = admin.get("/api/admin/transcriptions/ids?q=apple").json()["ids"]
    assert len(apples) == 600
    assert admin.get("/api/admin/transcriptions/ids?q=!!!").json()["ids"] == []
    assert bulk(admin, "delete", apples).json()["count"] == 600
    assert admin.get("/api/admin/transcriptions?q=apple").json()["items"] == []
    assert len(admin.get("/api/admin/transcriptions/ids").json()["ids"]) == 601


def test_bulk_star_and_export(admin: TestClient):
    first, second, third = seed(admin, "first", "second", "third")
    assert bulk(admin, "star", [first, third, 99999]).json()["count"] == 2
    assert admin.get("/api/admin/transcriptions/ids?starred=1").json()["ids"] == [third, first]
    markdown = bulk(admin, "export", [third, first]).text
    assert "second" not in markdown and markdown.index("first") < markdown.index("third")


def test_bulk_rejects_bad_requests(admin: TestClient, client_factory):
    ids = seed(admin, "keep")
    for bad in ([], None, ["1"], [True], "all"):
        assert bulk(admin, "delete", bad).status_code == 400
    assert bulk(admin, "explode", ids).status_code == 400
    assert admin.get("/api/admin/transcriptions/ids").json()["ids"] == ids
    stranger, _, _ = client_factory()
    assert bulk(stranger, "delete", ids).status_code == 401


# ------------------------------------------------------------------------ time saved


def test_time_saved_uses_the_typing_speed_and_only_spoken_words(admin: TestClient):
    seed(admin, " ".join(["word"] * 80), duration=30.0)
    seed(admin, " ".join(["typed"] * 500), duration=None)
    stats = admin.get("/api/admin/stats").json()
    assert (stats["typing_wpm"], stats["time_saved_seconds_total"]) == (40, 90.0)
    assert admin.post("/api/admin/settings", json={"typing_wpm": 80}).status_code == 200
    assert admin.get("/api/admin/stats").json()["time_saved_seconds_today"] == 30.0
    admin.post("/api/admin/settings", json={"typing_wpm": 300})
    assert admin.get("/api/admin/stats").json()["time_saved_seconds_total"] == 0
    assert admin.post("/api/admin/settings", json={"typing_wpm": 0}).status_code == 400
