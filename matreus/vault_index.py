"""A searchable index of the Obsidian vault, kept in a local SQLite file.

Agents (phase 1) and the app's screens ask the index which notes exist, what
they link to, and which visibility markers they carry, instead of reading the
whole vault every time. The vault stays the source of truth: the index lives
outside it (in the app's local data folder), is only ever read from the vault,
and can be deleted and rebuilt at any time.

    index = VaultIndex(vault_path, db_path)
    index.refresh()                  # add new notes, update changed ones, drop deleted ones
    index.search("abbey")            # notes whose name or headings match
    index.backlinks("Brother Aldous")  # notes that link to it

The index never stores note text, only structure: name, folder, tags, headings,
links, and markers. Reading the text still goes through the vault and
matreus.visibility.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from matreus import visibility
from matreus.links import wikilink_names

# Folders Obsidian keeps for itself, and old drafts the DM prefixes with `zz`.
SKIP_DIRS = {".obsidian", ".trash", ".git"}
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
# Inline tags, including session date tags (`#2026-01-10`), which mark what's new since a session.
TAG = re.compile(r"(?<![\w&/#])#(\d{4}-\d{2}-\d{2}|[A-Za-z][\w/-]*)")

SCHEMA_VERSION = 2
SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    path TEXT PRIMARY KEY,          -- vault-relative, forward slashes
    name TEXT NOT NULL,             -- file name without .md, as [[links]] use it
    name_key TEXT NOT NULL,         -- name.casefold(), for case-insensitive lookups in any script
    folder TEXT NOT NULL,
    mtime REAL NOT NULL,
    tags TEXT NOT NULL,             -- JSON list
    headings TEXT NOT NULL,         -- JSON list
    links TEXT NOT NULL,            -- JSON list of linked note names
    has_vault_only INTEGER NOT NULL,
    has_do_not_sync INTEGER NOT NULL,
    is_wip INTEGER NOT NULL,
    has_placeholder INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS notes_name ON notes (name_key);
CREATE TABLE IF NOT EXISTS links (
    source TEXT NOT NULL,           -- path of the linking note
    target TEXT NOT NULL            -- linked note name, casefolded
);
CREATE INDEX IF NOT EXISTS links_target ON links (target);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@dataclass
class NoteEntry:
    path: str
    name: str
    folder: str
    mtime: float
    tags: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    has_vault_only: bool = False
    has_do_not_sync: bool = False
    is_wip: bool = False
    has_placeholder: bool = False


@dataclass
class RefreshReport:
    added: int = 0
    updated: int = 0
    removed: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list)   # notes that couldn't be read, with why
    seconds: float = 0.0


@dataclass
class IndexStats:
    notes: int
    wip: int
    without_vault_only: int     # neither a Vault-only line nor a Do-not-sync cut
    with_placeholder: int
    refreshed_at: str | None


def parse_note(text: str, relative: str, mtime: float) -> NoteEntry:
    """The index entry for one note's text."""
    original = text
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    tags: list[str] = []
    match = FRONT_MATTER.match(text)
    if match:
        try:
            front = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            front = {}
        raw_tags = front.get("tags") if isinstance(front, dict) else None
        if isinstance(raw_tags, str):
            raw_tags = [raw_tags]
        tags = [str(tag).lstrip("#") for tag in raw_tags or []]
        text = text[match.end():]
    visible = visibility.strip_comments(text)
    for tag in TAG.findall(visible):
        if tag not in tags:
            tags.append(tag)
    path = Path(relative)
    return NoteEntry(
        path=relative,
        name=path.stem,
        folder=path.parent.as_posix() if path.parent != Path(".") else "",
        mtime=mtime,
        tags=tags,
        headings=[m.group(2) for m in HEADING.finditer(visible) if not visibility.TAG_LINE.match(m.group(0))],
        links=wikilink_names(visible),
        has_vault_only=visibility.VAULT_ONLY.search(text) is not None,
        has_do_not_sync=visibility.DO_NOT_SYNC.search(text) is not None,
        is_wip=visibility.is_wip(original),
        has_placeholder=visibility.has_placeholder(text),
    )


class VaultIndex:
    """The index for one vault. Safe to use from several threads: each call opens its own connection."""

    def __init__(self, vault: Path, db_path: Path):
        self.vault = Path(vault)
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            # The index is only a cache: if it was made by an older version, start over.
            if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                db.executescript("DROP TABLE IF EXISTS notes; DROP TABLE IF EXISTS links; DROP TABLE IF EXISTS meta;")
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            db.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    # --- Updating ----------------------------------------------------------

    def vault_notes(self) -> dict[str, Path]:
        """Every note in the vault, by vault-relative path."""
        notes = {}
        for path in self.vault.rglob("*.md"):
            relative = path.relative_to(self.vault)
            if SKIP_DIRS.intersection(relative.parts) or any(p.lower().startswith("zz") for p in relative.parts):
                continue
            notes[relative.as_posix()] = path
        return notes

    def refresh(self) -> RefreshReport:
        """Bring the index up to date with the vault, re-reading only notes whose file changed."""
        started = time.monotonic()
        report = RefreshReport()
        on_disk = self.vault_notes()
        with closing(self._connect()) as db, db:
            known = {row["path"]: row["mtime"] for row in db.execute("SELECT path, mtime FROM notes")}
            for relative in known.keys() - on_disk.keys():
                self._delete(db, relative)
                report.removed += 1
            for relative, path in sorted(on_disk.items()):
                try:
                    mtime = path.stat().st_mtime
                    if known.get(relative) == mtime:
                        report.unchanged += 1
                        continue
                    self._store(db, parse_note(path.read_text(encoding="utf-8"), relative, mtime))
                except (OSError, UnicodeDecodeError) as error:
                    report.errors.append(f"{relative}: {error}")
                    continue
                if relative in known:
                    report.updated += 1
                else:
                    report.added += 1
            db.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('refreshed_at', ?)",
                (time.strftime("%Y-%m-%dT%H:%M:%S%z"),),
            )
        report.seconds = round(time.monotonic() - started, 3)
        return report

    def update_file(self, path: Path) -> None:
        """Re-index one note (called by the file watcher). A missing file is removed from the index."""
        relative = Path(path).resolve().relative_to(self.vault.resolve()).as_posix()
        with closing(self._connect()) as db, db:
            if not Path(path).is_file():
                self._delete(db, relative)
                return
            text = Path(path).read_text(encoding="utf-8")
            self._store(db, parse_note(text, relative, Path(path).stat().st_mtime))

    def remove_file(self, path: Path) -> None:
        relative = Path(path).resolve().relative_to(self.vault.resolve()).as_posix()
        with closing(self._connect()) as db, db:
            self._delete(db, relative)

    @staticmethod
    def _store(db: sqlite3.Connection, entry: NoteEntry) -> None:
        db.execute("DELETE FROM links WHERE source = ?", (entry.path,))
        db.execute(
            "INSERT OR REPLACE INTO notes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                entry.path, entry.name, entry.name.casefold(), entry.folder, entry.mtime,
                json.dumps(entry.tags), json.dumps(entry.headings), json.dumps(entry.links),
                entry.has_vault_only, entry.has_do_not_sync, entry.is_wip, entry.has_placeholder,
            ),
        )
        db.executemany("INSERT INTO links VALUES (?, ?)", [(entry.path, name.casefold()) for name in entry.links])

    @staticmethod
    def _delete(db: sqlite3.Connection, relative: str) -> None:
        db.execute("DELETE FROM notes WHERE path = ?", (relative,))
        db.execute("DELETE FROM links WHERE source = ?", (relative,))

    # --- Reading -----------------------------------------------------------

    def notes(self, folder: str | None = None) -> list[NoteEntry]:
        """Every indexed note, or those in one folder (and its subfolders)."""
        query, params = "SELECT * FROM notes", ()
        if folder:
            query, params = "SELECT * FROM notes WHERE folder = ? OR folder LIKE ?", (folder, folder.rstrip("/") + "/%")
        with closing(self._connect()) as db:
            return [_entry(row) for row in db.execute(query + " ORDER BY path", params)]

    def get(self, name: str) -> NoteEntry | None:
        """A note by name, the way a [[link]] finds it (case-insensitive; first by path if names repeat)."""
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM notes WHERE name_key = ? ORDER BY path LIMIT 1", (name.casefold(),)).fetchone()
        return _entry(row) if row else None

    def search(self, text: str, limit: int = 50) -> list[NoteEntry]:
        """Notes whose name or headings contain `text` (case-insensitive), names first."""
        pattern = f"%{text}%"
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT *, (name LIKE ?) AS by_name FROM notes WHERE name LIKE ? OR headings LIKE ? "
                "ORDER BY by_name DESC, path LIMIT ?",
                (pattern, pattern, pattern, limit),
            ).fetchall()
        return [_entry(row) for row in rows]

    def backlinks(self, name: str) -> list[str]:
        """Paths of the notes that link to `name`."""
        with closing(self._connect()) as db:
            rows = db.execute("SELECT DISTINCT source FROM links WHERE target = ? ORDER BY source", (name.casefold(),))
            return [row["source"] for row in rows]

    def stats(self) -> IndexStats:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT COUNT(*) AS notes, SUM(is_wip) AS wip, SUM(NOT has_vault_only AND NOT has_do_not_sync) AS without_vault_only, "
                "SUM(has_placeholder) AS with_placeholder FROM notes"
            ).fetchone()
            refreshed = db.execute("SELECT value FROM meta WHERE key = 'refreshed_at'").fetchone()
        return IndexStats(
            notes=row["notes"], wip=row["wip"] or 0, without_vault_only=row["without_vault_only"] or 0,
            with_placeholder=row["with_placeholder"] or 0, refreshed_at=refreshed["value"] if refreshed else None,
        )


def _entry(row: sqlite3.Row) -> NoteEntry:
    return NoteEntry(
        path=row["path"], name=row["name"], folder=row["folder"], mtime=row["mtime"],
        tags=json.loads(row["tags"]), headings=json.loads(row["headings"]), links=json.loads(row["links"]),
        has_vault_only=bool(row["has_vault_only"]), has_do_not_sync=bool(row["has_do_not_sync"]),
        is_wip=bool(row["is_wip"]), has_placeholder=bool(row["has_placeholder"]),
    )


def as_dict(entry: NoteEntry) -> dict:
    return asdict(entry)
