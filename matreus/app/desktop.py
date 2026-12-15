"""Open Matreus in a native window: `matreus-app`.

Starts the API server (server.py) on a free 127.0.0.1 port in a background
thread, then shows the UI in a pywebview window, which uses Edge WebView2 on
Windows (the same engine Tauri uses there). Closing the window stops the server.

The window is only a viewer. It loads the UI from the local server like a
browser tab would, and the UI talks to Python only over HTTP, never through
pywebview's JavaScript bridge. Native features the UI needs (a folder picker,
for now) go through the server, which asks the window. That keeps a later move
to Tauri down to swapping this file and the installer.
"""

from __future__ import annotations

import secrets
import sys
import threading
import time

from matreus.app.server import NativeBridge, bind_loopback, create_app, make_server


def main(argv: list[str] | None = None) -> int:
    try:
        import webview
    except ImportError:
        print("error: pywebview isn't installed. Run: pip install -e \".[app]\"", file=sys.stderr)
        return 1

    token = secrets.token_urlsafe(32)   # new every launch; never saved anywhere
    sock = bind_loopback()
    port = sock.getsockname()[1]
    native = NativeBridge()
    server = make_server(create_app(token=token, port=port, native=native))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    deadline = time.monotonic() + 15
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            print("error: the local server didn't start.", file=sys.stderr)
            return 1
        time.sleep(0.05)

    # The token rides in the URL fragment: the UI reads it, and browsers never send fragments to a server.
    native.window = webview.create_window(
        "Matreus", f"http://127.0.0.1:{port}/#token={token}",
        width=1280, height=840, min_size=(960, 640), background_color="#f4ecd8",
    )
    webview.start(private_mode=True)   # no cookies or storage kept between launches

    server.should_exit = True
    thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
