"""Real vaults are messier than the sample. These notes are the awkward cases:
broken links, odd or malformed frontmatter, Windows line endings, non-ASCII and
punctuation-heavy names, duplicates, and a large vault. Every piece of DM-only
content contains
"hushmark", and none may reach the site, whatever else goes wrong.

A note the tools can't read safely must be held back (fail closed), not
published whole and not crash the whole sync.
"""

import time

import pytest

from matreus.chapters import plan_chapter
from matreus.vault_index import VaultIndex
from matreus.visibility import SourceNote, is_wip, require_no_spoiler_leaks

from conftest import vault_notes

CANARY = "hushmark"
VAULT_ONLY = "%% ---- Vault only: nothing below this line is published. ---- %%"

MESSY_NOTES = {
    # Non-ASCII names, and punctuation the real vault path also has.
    "Characters/Élodie Brûlé.md": f"*A baker in the old quarter.*\n\nÉlodie sells bread at dawn.\n\n{VAULT_ONLY}\n\nHushmark: Élodie poisons the duke's bread.\n",
    "Places/東の塔.md": f"*An eastern tower.*\n\nThe tower is older than the city.\n\n{VAULT_ONLY}\n\nHushmark: the tower is a sleeping golem.\n",
    "Places/Salt & Smoke Inn.md": f"*An inn on the docks.*\n\nGood stew, bad company.\n\n{VAULT_ONLY}\n\nHushmark: the innkeeper runs the smugglers.\n",
    # Windows line endings, a byte-order mark, and a shouting Vault-only line.
    "Characters/Crlf Carter.md": ("﻿*A clerk.*\n\nCarter keeps the ledgers.\n\n%% VAULT ONLY %%\n\nHushmark: Carter forges the ledgers.\n").replace("\n", "\r\n"),
    # Frontmatter the YAML parser can't read: held back, not published, not a crash.
    "Characters/Broken Frontmatter.md": f"---\ntags: [unclosed\nalias: x\n---\n*A guard.*\n\nThe guard yawns.\n\n{VAULT_ONLY}\n\nHushmark: the guard sold the gate key.\n",
    # Frontmatter that never closes.
    "Characters/Unclosed Frontmatter.md": f"---\ntags: [canon]\n*A sailor.*\n\nThe sailor sings.\n\n{VAULT_ONLY}\n\nHushmark: the sailor is a sea hag.\n",
    # Frontmatter that's a plain string or empty.
    "Characters/Odd Frontmatter.md": f"---\njust a string\n---\n*A cook.*\n\nThe cook burns everything.\n\n{VAULT_ONLY}\n\nHushmark: the cook is the lost prince.\n",
    "Characters/Empty Frontmatter.md": f"---\n---\n*A cat.*\n\nThe cat sleeps on the bar.\n\n{VAULT_ONLY}\n\nHushmark: the cat is a polymorphed archmage.\n",
    # Not ready, marked in Obsidian's frontmatter tags instead of inline.
    "Characters/Frontmatter Wip.md": "---\ntags:\n  - wip\n---\n*A spy.*\n\nHushmark: the spy reports to the queen herself.\n",
    "Characters/Frontmatter Wip String.md": "---\ntags: npc, wip\n---\n*A scout.*\n\nHushmark: the scout is already dead.\n",
    # A note with nothing public at all, and an empty file.
    "Characters/All Dm Only.md": "Hushmark: this whole note is DM material.\n",
    "Characters/Empty.md": "",
    # Same name in two folders: Obsidian picks one; either way no DM-only content may leak.
    "Characters/Twin.md": f"*The first twin.*\n\nOne of two.\n\n{VAULT_ONLY}\n\nHushmark: the first twin is the killer.\n",
    "Places/Twin.md": f"*A village called Twin.*\n\nTwo wells.\n\n{VAULT_ONLY}\n\nHushmark: the second well leads to the underdark.\n",
}

CHAPTER = """*The party wanders the old quarter.*

## 1. Odd Company

#2026-02-01
You met [[Élodie Brûlé]] and [[Crlf Carter]], saw [[東の塔]], and ate at the [[Salt & Smoke Inn|inn]].
The [[Broken Frontmatter]], [[Unclosed Frontmatter]], [[Odd Frontmatter]], and [[Empty Frontmatter]] all waved.
[[Frontmatter Wip]] and [[Frontmatter Wip String]] watched. Nobody read [[All Dm Only]] or [[Empty]].
You visited [[Twin]], asked about [[Nobody At All]], [[Folder/Missing|someone]], [[Élodie Brûlé#Bread]], and [[broken link
%% [[Hushmark Hidden]] %%

%% Do not sync anything below this line %%

## DM Notes

Hushmark: the whole quarter is a dream.
"""


@pytest.fixture
def messy_campaign(sample_campaign):
    vault = sample_campaign.vault
    for name, text in MESSY_NOTES.items():
        path = vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    (vault / "Campaign Story" / "III. The Old Quarter.md").write_text(CHAPTER, encoding="utf-8")
    (vault / "Characters" / "Not Utf8.md").write_bytes(b"\xff\xfe\x00 Hushmark: latin-1 junk \xe9\n")
    return sample_campaign


def published(plan) -> list[str]:
    return [plan.new_text] + [linked.new_text for linked in plan.linked_pages if linked.status == "publish"]


def test_no_spoiler_leaks_from_a_messy_vault(messy_campaign):
    plan = plan_chapter(messy_campaign, 3)
    for text in published(plan):
        assert CANARY not in text.lower()
    sources = [SourceNote(text) for path, text in vault_notes_safe(messy_campaign.vault).items()]
    for text in published(plan):
        require_no_spoiler_leaks(text, sources)


def test_each_awkward_link_is_sorted_safely(messy_campaign):
    statuses = {linked.name: linked.status for linked in plan_chapter(messy_campaign, 3).linked_pages}
    assert statuses["Élodie Brûlé"] == "publish"
    assert statuses["東の塔"] == "publish"
    assert statuses["Salt & Smoke Inn"] == "publish"
    assert statuses["Crlf Carter"] == "publish"
    assert statuses["Empty Frontmatter"] == "publish"
    # Unreadable or unready notes are held back, never published whole.
    assert statuses["Broken Frontmatter"] == "blocked"
    assert statuses["Frontmatter Wip"] == "wip"
    assert statuses["Frontmatter Wip String"] == "wip"
    assert statuses["All Dm Only"] == "blocked"
    assert statuses["Empty"] == "blocked"
    assert statuses["Nobody At All"] == "missing"
    assert statuses["Missing"] == "missing"
    assert "Hushmark Hidden" not in statuses          # a link inside a comment is ignored


def test_unicode_and_ampersand_names_get_safe_urls(messy_campaign):
    urls = {linked.name: linked.url for linked in plan_chapter(messy_campaign, 3).linked_pages if linked.url}
    assert urls["Salt & Smoke Inn"] == "/wiki/salt-smoke-inn/"
    assert urls["Élodie Brûlé"] == "/wiki/elodie-brule/"
    assert urls["東の塔"] == "/wiki/page-7914d7f1/"      # no Latin letters: a stable code, never an empty slug
    assert all(url.isascii() and "//" not in url for url in urls.values())


def test_frontmatter_tags_count_for_wip():
    assert is_wip("---\ntags:\n  - wip\n---\nText.")
    assert is_wip("---\ntags: [canon, WIP]\n---\nText.")
    assert is_wip("---\ntags: npc, wip\n---\nText.")
    assert not is_wip("---\ntags: [wipe-out]\n---\nText.")


def test_index_survives_a_messy_vault(messy_campaign, tmp_path):
    index = VaultIndex(messy_campaign.vault, tmp_path / "index.sqlite3")
    report = index.refresh()
    assert [error.split(":")[0] for error in report.errors] == ["Characters/Not Utf8.md"]
    assert index.get("élodie brûlé").has_vault_only
    assert index.get("東の塔") is not None
    assert index.get("Crlf Carter").has_vault_only
    assert index.get("Frontmatter Wip").is_wip
    assert index.get("Broken Frontmatter").tags == []      # unreadable frontmatter: no tags, no crash
    assert "Campaign Story/III. The Old Quarter.md" in index.backlinks("Salt & Smoke Inn")


def test_a_large_vault(sample_campaign, tmp_path):
    """About the size of a long campaign: 3,000 notes. Indexing and a re-check stay quick."""
    vault = sample_campaign.vault
    for i in range(3000):
        folder = vault / "Bulk" / f"Folder {i % 30}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"Note {i}.md").write_text(
            f"*Note {i}.*\n\nLinks to [[Note {(i + 1) % 3000}]].\n\n{VAULT_ONLY}\n\nHushmark {i}.\n", encoding="utf-8",
        )
    index = VaultIndex(vault, tmp_path / "index.sqlite3")
    started = time.monotonic()
    assert index.refresh().added == 3018
    first = time.monotonic() - started
    started = time.monotonic()
    assert index.refresh().unchanged == 3018
    second = time.monotonic() - started
    assert first < 30 and second < 10, (first, second)
    assert index.backlinks("Note 0") == ["Bulk/Folder 29/Note 2999.md"]


def vault_notes_safe(vault):
    """Like vault_notes, but skips files that aren't UTF-8 (the tools skip them too)."""
    notes = {}
    for path in vault.rglob("*.md"):
        try:
            notes[path.relative_to(vault).as_posix()] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return notes
