"""Where the app keeps its own files, outside the repo and outside the vault.

- Settings (small, worth keeping): %APPDATA%\\Matreus on Windows.
- Local data (caches, logs; safe to delete): %LOCALAPPDATA%\\Matreus on Windows.

Other systems use ~/.config/matreus and ~/.local/share/matreus. Set
MATREUS_HOME to put both under one folder instead (tests do this).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def settings_dir() -> Path:
    if os.environ.get("MATREUS_HOME"):
        return Path(os.environ["MATREUS_HOME"]) / "settings"
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "Matreus"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "matreus"


def local_data_dir() -> Path:
    if os.environ.get("MATREUS_HOME"):
        return Path(os.environ["MATREUS_HOME"]) / "data"
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "Matreus"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "matreus"


def index_path(slug: str) -> Path:
    """The vault index for one campaign. Deleting it is always safe: it's rebuilt from the vault."""
    return local_data_dir() / "index" / f"{slug}.sqlite3"
