"""Whisper Live, the installable web app at /app/."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from whisper_hub.app import ASSET_VERSIONS


def test_app_page_links_manifest_icons_and_versioned_assets(client: TestClient):
    response = client.get("/app/")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    page = response.text
    assert '<link rel="manifest" href="/app/manifest.webmanifest">' in page
    assert "/static/icons/apple-touch-icon.png" in page
    assert f"/static/live/live.js?v={ASSET_VERSIONS['/static/live/live.js']}" in page
    assert f"/static/live/live.css?v={ASSET_VERSIONS['/static/live/live.css']}" in page
    assert "__LIVE" not in page
    assert '<a class="icon-btn" id="open-dashboard" href="/" target="_blank"' in page
    again = client.get("/app/", headers={"If-None-Match": response.headers["etag"]})
    assert again.status_code == 304


def test_app_redirects_to_the_trailing_slash(client: TestClient):
    response = client.get("/app", follow_redirects=False)
    assert response.status_code == 308 and response.headers["location"] == "/app/"


def test_manifest_is_installable(client: TestClient):
    response = client.get("/app/manifest.webmanifest")
    assert response.headers["content-type"].startswith("application/manifest+json")
    manifest = json.loads(response.text)
    assert manifest["start_url"] == "/app/" and manifest["scope"] == "/app/"
    assert manifest["display"] == "standalone"
    sizes = {icon["sizes"] for icon in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any(icon["purpose"] == "maskable" for icon in manifest["icons"])
    for icon in manifest["icons"]:
        image = client.get(icon["src"])
        assert image.status_code == 200 and image.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_service_worker_is_served_from_the_app_scope(client: TestClient):
    response = client.get("/app/sw.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["cache-control"] == "no-cache"
    assert "addEventListener(\"fetch\"" in response.text


def test_live_assets_get_immutable_caching_when_versioned(client: TestClient):
    path = "/static/live/live.js"
    response = client.get(f"{path}?v={ASSET_VERSIONS[path]}")
    assert response.status_code == 200
    assert "immutable" in response.headers["cache-control"]


def test_pairing_page_offers_whisper_live_with_the_key_in_the_fragment(admin: TestClient):
    created = admin.post("/api/admin/devices", json={"name": "Phone", "kind": "iphone"}).json()
    page = admin.post(f"/pair/{created['pairing']['code']}").text
    assert "Open Whisper Live" in page
    assert "/app/#key=whk_" in page


def test_every_device_guide_offers_whisper_live(admin: TestClient):
    kinds = {kind["kind"]: kind for kind in admin.get("/api/admin/setup").json()["kinds"]}
    for kind in ("iphone", "mac", "windows", "linux", "android"):
        titles = [alt["title"] for alt in kinds[kind]["alternatives"]]
        assert any("Whisper Live" in title for title in titles), kind


def test_whisper_live_guides_require_a_trusted_certificate(admin: TestClient):
    kinds = {kind["kind"]: kind for kind in admin.get("/api/admin/setup").json()["kinds"]}
    for kind in kinds.values():
        if kind["kind"] == "other":
            continue
        assert "Whisper Live" in kind["client"], kind["kind"]
        live = next(alt for alt in kind["alternatives"] if "Whisper Live" in alt["title"])
        assert any("trusts" in step for step in live["steps"])
