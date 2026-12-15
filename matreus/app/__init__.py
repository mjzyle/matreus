"""The Matreus desktop app: a local FastAPI server (server.py) shown in a native window (desktop.py).

The React UI (ui/ in the repo) talks to the server only over HTTP at
127.0.0.1, never through the window's JavaScript bridge, so the window shell
can be swapped (pywebview today, maybe Tauri later) without touching the
server or the UI.
"""
