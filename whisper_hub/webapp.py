"""Whisper Live: the installable web app (PWA) for live dictation, served at ``/app/``.

The page signs in with a device key kept in the browser, so a phone never needs the
dashboard password. It streams to ``/v1/realtime`` like any other client.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

MANIFEST = {
    "name": "Whisper Live",
    "short_name": "Whisper",
    "description": "Live dictation with your Whisper Hub: text appears as you speak.",
    "id": "/app/",
    "start_url": "/app/",
    "scope": "/app/",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#f6f6f9",
    "theme_color": "#6355f5",
    "icons": [
        {"src": "/static/icons/app-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/static/icons/app-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {
            "src": "/static/icons/app-maskable-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "maskable",
        },
    ],
}


def register(app: FastAPI, static_dir: Path, versions: dict[str, str]) -> None:
    html = (
        (static_dir / "live" / "index.html")
        .read_text(encoding="utf-8")
        .replace("__LIVE_JS__", versions["/static/live/live.js"])
        .replace("__LIVE_CSS__", versions["/static/live/live.css"])
    )
    etag = '"' + hashlib.sha256(html.encode("utf-8")).hexdigest()[:32] + '"'
    manifest = json.dumps(MANIFEST, separators=(",", ":"))
    worker = static_dir / "live" / "sw.js"

    @app.get("/app", include_in_schema=False)
    async def app_redirect() -> RedirectResponse:
        return RedirectResponse("/app/", status_code=308)

    @app.get("/app/", include_in_schema=False)
    async def app_page(request: Request) -> Response:
        if etag in {value.strip() for value in (request.headers.get("if-none-match") or "").split(",")}:
            return Response(status_code=304, headers={"Cache-Control": "no-cache", "ETag": etag})
        return HTMLResponse(html, headers={"Cache-Control": "no-cache", "ETag": etag})

    @app.get("/app/manifest.webmanifest", include_in_schema=False)
    async def app_manifest() -> Response:
        return Response(manifest, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})

    @app.get("/app/sw.js", include_in_schema=False)
    async def app_worker() -> FileResponse:
        # Served from /app/ so its scope covers the app; never cached, so updates land.
        return FileResponse(worker, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
