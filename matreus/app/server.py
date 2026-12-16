"""The app's local API server: FastAPI on 127.0.0.1, guarded by a per-launch token.

The React UI is the only intended client. Three guards keep everything else out
(see docs/security.md, "Another program drives the app"):

1. **Loopback only.** The server binds 127.0.0.1, so other machines can't reach it.
2. **A per-launch token.** Every /api request must carry ``X-Matreus-Token``.
   The token is random, made fresh at each launch, and handed to the UI in the
   URL fragment (``#token=...``), which browsers never send to a server.
3. **Host and Origin checks.** A request must name this server as its Host
   (stops DNS-rebinding tricks) and, if it has an Origin, come from this
   server's own page (stops other web pages open in a browser). There is no
   CORS, so a browser won't even let another site send the token header.

Run it headless, for development or as a Tauri sidecar later:

    matreus-server                  # random port; prints {"url", "port", "token"} as JSON
    matreus-server --port 8765      # fixed port (the UI dev server proxies to it)

The token comes from the MATREUS_SERVER_TOKEN environment variable if set, so
a parent process can choose it. It is never accepted as a command-line
argument, since other programs can read a process's command line.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import sys
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.types import ASGIApp, Receive, Scope, Send

from matreus import rulebooks
from matreus.app.paths import index_path
from matreus.app.settings import LocalSettings, describe_locations
from matreus.config import CAMPAIGNS_DIR, list_campaigns, load_campaign, read_campaign_yaml
from matreus.vault_index import VaultIndex

TOKEN_HEADER = "x-matreus-token"
STATIC_DIR = Path(__file__).parent / "static"   # the built UI (ui/ -> npm run build)
LOOPBACK_NAMES = ("127.0.0.1", "localhost")
SECURITY_HEADERS = [
    # The page may load only its own scripts, styles, and API: no inline scripts, nothing remote.
    (b"content-security-policy",
     b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
     b"connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"cache-control", b"no-store"),
]


# ---------------------------------------------------------------------------
# The guard
# ---------------------------------------------------------------------------

class LocalOnlyGuard:
    """ASGI middleware that refuses any request that isn't from this app's own UI.

    Written as plain ASGI (not a decorator per route) so that every route,
    including ones added later and WebSockets, is covered by default.
    """

    def __init__(self, app: ASGIApp, token: str, port: int):
        self.app = app
        self.token = token.encode()
        self.hosts = {f"{name}:{port}".encode() for name in LOOPBACK_NAMES}
        self.origins = {f"http://{name}:{port}" for name in LOOPBACK_NAMES}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        problem = self._check(scope["path"], headers)
        if problem:
            status, message = problem
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            await JSONResponse({"detail": message}, status_code=status)(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                message["headers"] = list(message["headers"]) + SECURITY_HEADERS
            await send(message)
        await self.app(scope, receive, send_with_headers)

    def _check(self, path: str, headers: dict[bytes, bytes]) -> tuple[int, str] | None:
        if headers.get(b"host") not in self.hosts:
            return 403, "Unexpected Host."
        origin = headers.get(b"origin")
        if origin is not None and origin.decode("latin-1") not in self.origins:
            return 403, "Requests from other web pages are not allowed."
        if path == "/api" or path.startswith("/api/"):
            supplied = headers.get(TOKEN_HEADER.encode(), b"")
            # compare_digest takes the same time whether the first or last character differs,
            # so the token can't be guessed one character at a time from response timings.
            if not secrets.compare_digest(supplied, self.token):
                return 401, "Missing or wrong app token."
        return None


# ---------------------------------------------------------------------------
# Native services (folder picker, ...). The window sets these; headless has none.
# ---------------------------------------------------------------------------

class NativeBridge:
    """What the native window can do for the UI. desktop.py fills in `window`."""

    def __init__(self):
        self.window = None

    def pick_folder(self, start: str | None = None) -> str | None:
        if self.window is None:
            raise HTTPException(501, "The folder picker only works in the desktop window. Type the path instead.")
        import webview
        result = self.window.create_file_dialog(webview.FileDialog.FOLDER, directory=start or "")
        return result[0] if result else None


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class LocationsUpdate(BaseModel):
    values: dict[str, str | None]


class RulebookChoiceIn(BaseModel):
    book: str
    edition: str = ""
    pages: str | None = None


class RulebooksUpdate(BaseModel):
    choices: dict[str, RulebookChoiceIn]


class PickFolder(BaseModel):
    start: str | None = None


# ---------------------------------------------------------------------------
# The app
# ---------------------------------------------------------------------------

def create_app(
    token: str, port: int, native: NativeBridge | None = None, settings: LocalSettings | None = None,
    campaigns_dir: Path = CAMPAIGNS_DIR, static_dir: Path = STATIC_DIR,
) -> ASGIApp:
    """The API, wrapped in the guard. `port` must be the port the server is bound to."""
    if len(token) < 32:
        raise ValueError("The app token must be at least 32 characters.")
    native = native or NativeBridge()
    settings = settings or LocalSettings()
    indexes: dict[str, VaultIndex] = {}
    watchers: dict[str, object] = {}
    lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        for watcher in watchers.values():
            watcher.stop()

    # The interactive /docs pages are off: they'd load scripts from a CDN, which the CSP blocks anyway.
    api = FastAPI(title="Matreus", docs_url=None, redoc_url=None, openapi_url="/api/openapi.json", lifespan=lifespan)

    def campaign_data(slug: str) -> dict:
        try:
            return read_campaign_yaml(slug, campaigns_dir)
        except FileNotFoundError as error:
            raise HTTPException(404, str(error)) from None

    def campaign_config(slug: str):
        campaign_data(slug)
        try:
            return load_campaign(slug, env=settings.env_for(slug), campaigns_dir=campaigns_dir)
        except (RuntimeError, KeyError, OSError) as error:
            raise HTTPException(409, f"The campaign isn't set up on this machine yet: {error}") from None

    def vault_index(slug: str, watch: bool = True) -> VaultIndex:
        config = campaign_config(slug)
        with lock:
            index = indexes.get(slug)
            if index is None or index.vault != config.vault:
                if slug in watchers:
                    watchers.pop(slug).stop()
                index = indexes[slug] = VaultIndex(config.vault, index_path(slug))
                if watch:
                    from matreus.vault_watch import VaultWatcher
                    watchers[slug] = VaultWatcher(index)
                    watchers[slug].start()
            return index

    @api.get("/api/health")
    def health():
        return {"app": "matreus", "status": "ok"}

    @api.get("/api/campaigns")
    def campaigns():
        found = []
        for slug in list_campaigns(campaigns_dir):
            found.append({"slug": slug, "name": campaign_data(slug).get("name", slug)})
        last = settings.last_campaign()
        return {"campaigns": found, "last": last if last in {c["slug"] for c in found} else None}

    @api.get("/api/campaigns/{slug}")
    def campaign(slug: str):
        data = campaign_data(slug)
        settings.set_last_campaign(slug)
        locations = describe_locations(data, settings.env_for(slug))
        vault = data.get("sources", {}).get("obsidian_vault", {})
        site = data.get("publishing", {}).get("site_repo", {})
        choices = rulebooks.parse_rulebooks(data.get("rulebooks"))
        problems = [
            f"{loc.label} isn't set." if loc.value is None else f"{loc.label} doesn't exist: {loc.value}"
            for loc in locations if loc.kind == "folder" and not loc.exists
        ]
        return {
            "slug": slug,
            "name": data.get("name", slug),
            "ready": not problems,
            "problems": problems,
            "locations": [asdict(loc) for loc in locations],
            "story_dir": vault.get("story_dir"),
            "site": {key: site.get(key) for key in ("generator", "chapters_dir", "images_dir", "images_url")},
            "wiki": [{"name": name, **category} for name, category in (data.get("wiki") or {}).items()],
            "linked_pages": data.get("linked_pages"),
            "home": data.get("home"),
            "mechanics": data.get("mechanics"),
            "handouts": data.get("handouts"),
            "rulebooks": {kind: {**asdict(choice), "label": choice.label} for kind, choice in choices.items()},
            "page_files": sorted(p.name for p in (campaigns_dir / slug).glob("*.y*ml") if p.name != "campaign.yaml"),
        }

    @api.put("/api/campaigns/{slug}/locations")
    def update_locations(slug: str, update: LocationsUpdate):
        data = campaign_data(slug)
        known = {loc.env: loc for loc in describe_locations(data, {})}
        for name, value in update.values.items():
            if name not in known:
                raise HTTPException(400, f"{name} isn't a location this campaign uses.")
            if value and known[name].kind == "folder":
                path = Path(value)
                if not path.is_absolute() or not path.is_dir():
                    raise HTTPException(400, f"{known[name].label}: not an existing folder: {value}")
        settings.set_env(slug, update.values)
        with lock:   # the vault may have moved: the next index call starts fresh
            indexes.pop(slug, None)
        return campaign(slug)

    @api.get("/api/rulebooks/catalog")
    def rulebook_catalog():
        return rulebooks.catalog()

    @api.put("/api/campaigns/{slug}/rulebooks")
    def update_rulebooks(slug: str, update: RulebooksUpdate):
        campaign_data(slug)
        choices = {kind: rulebooks.RulebookChoice(**choice.model_dump()) for kind, choice in update.choices.items()}
        try:
            rulebooks.save_rulebooks(campaigns_dir / slug / "campaign.yaml", choices)
        except ValueError as error:
            raise HTTPException(400, str(error)) from None
        return campaign(slug)

    @api.get("/api/campaigns/{slug}/index")
    def index_status(slug: str):
        return asdict(vault_index(slug).stats())

    @api.post("/api/campaigns/{slug}/index/refresh")
    def index_refresh(slug: str):
        index = vault_index(slug)
        report = index.refresh()
        return {"report": asdict(report), "stats": asdict(index.stats())}

    @api.get("/api/campaigns/{slug}/index/attention")
    def index_attention(slug: str):
        """Notes the DM may want to look at: not ready (#wip), no Vault-only line, or still #placeholder."""
        notes = vault_index(slug).notes()
        def names(test):
            return [note.path for note in notes if test(note)]
        return {
            "wip": names(lambda n: n.is_wip),
            "placeholder": names(lambda n: n.has_placeholder),
            "no_vault_only": names(lambda n: not n.has_vault_only and not n.has_do_not_sync),
        }

    @api.post("/api/native/pick-folder")
    def pick_folder(request: PickFolder):
        return {"path": native.pick_folder(request.start)}

    if (static_dir / "index.html").is_file():
        api.mount("/", StaticFiles(directory=static_dir, html=True), name="ui")
    else:
        @api.get("/", response_class=HTMLResponse)
        def no_ui():
            return (
                "<!doctype html><title>Matreus</title><body style='font-family:sans-serif;padding:2em'>"
                "<h1>Matreus</h1><p>The server is running, but the UI hasn't been built yet. "
                "Run <code>npm install</code> and <code>npm run build</code> in <code>ui/</code>, then restart.</p>"
            )

    return LocalOnlyGuard(api, token=token, port=port)


# ---------------------------------------------------------------------------
# Running it
# ---------------------------------------------------------------------------

def bind_loopback(port: int = 0) -> socket.socket:
    """A listening socket on 127.0.0.1. Port 0 lets the OS pick a free one."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform == "win32":
        # Stop another program from binding the same port on Windows.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(64)
    return sock


def make_server(app: ASGIApp):
    import uvicorn
    return uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False, lifespan="on"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-server",
        description="Run the Matreus API on 127.0.0.1 without a window. Prints the URL, port, and token as JSON.",
    )
    parser.add_argument("--port", type=int, default=0, help="port to listen on (default: a free one)")
    args = parser.parse_args(argv)

    token = os.environ.get("MATREUS_SERVER_TOKEN") or secrets.token_urlsafe(32)
    try:
        sock = bind_loopback(args.port)
        port = sock.getsockname()[1]
        app = create_app(token=token, port=port)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"url": f"http://127.0.0.1:{port}/#token={token}", "port": port, "token": token}), flush=True)
    make_server(app).run(sockets=[sock])
    return 0


if __name__ == "__main__":
    sys.exit(main())
