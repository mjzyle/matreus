"""Keep the vault index current while the app is open.

The DM edits the vault in Obsidian on the PC and on an iPad (synced through
iCloud), so notes change underneath the app. A watchdog observer re-indexes a
note whenever its file is created, changed, moved, or deleted. It only reads
the vault; it never writes to it.

    watcher = VaultWatcher(index)
    watcher.start()
    ...
    watcher.stop()
"""

from __future__ import annotations

import logging
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from matreus.vault_index import SKIP_DIRS, VaultIndex

log = logging.getLogger(__name__)


class _Handler(FileSystemEventHandler):
    def __init__(self, index: VaultIndex):
        self.index = index

    def _wanted(self, path: str) -> bool:
        relative = Path(path).resolve().relative_to(self.index.vault.resolve())
        return (
            relative.suffix.lower() == ".md"
            and not SKIP_DIRS.intersection(relative.parts)
            and not any(part.lower().startswith("zz") for part in relative.parts)
        )

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        try:
            if event.event_type in ("created", "modified", "closed") and self._wanted(event.src_path):
                self.index.update_file(Path(event.src_path))
            elif event.event_type == "deleted" and self._wanted(event.src_path):
                self.index.remove_file(Path(event.src_path))
            elif event.event_type == "moved":
                if self._wanted(event.src_path):
                    self.index.remove_file(Path(event.src_path))
                if self._wanted(event.dest_path):
                    self.index.update_file(Path(event.dest_path))
        except (OSError, ValueError, UnicodeDecodeError) as error:
            # A half-written file or an editor's temp file: the next event or refresh will catch up.
            log.debug("Skipped %s: %s", event.src_path, error)


class VaultWatcher:
    """Watches one vault and updates its index."""

    def __init__(self, index: VaultIndex):
        self.index = index
        self._observer = Observer()
        self._observer.schedule(_Handler(index), str(index.vault), recursive=True)

    def start(self) -> None:
        self._observer.start()

    def stop(self) -> None:
        self._observer.stop()
        self._observer.join(timeout=5)
