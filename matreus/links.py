"""Turn Obsidian [[wikilinks]] into links between pages on the campaign site.

In the vault, a chapter links to the notes it mentions: `[[Matreus]]`,
`[[Anzad the Reckless|Anzad]]`. On the site, a link only makes sense if its
target is published, so each sync builds a map of note name -> site URL for the
pages that are (or are about to be) on the site. A wikilink to a name in the map
becomes a Markdown link; anything else becomes plain text, as before.

    >>> link_wikilinks("Ask [[Matreus]] about [[Helmmar|the city]].", {"matreus": "/wiki/matreus/"})
    "Ask [Matreus]({{ '/wiki/matreus/' | relative_url }}) about the city."
"""

from __future__ import annotations

import re
from pathlib import Path

from matreus.chapters import VAULT_SKIP_DIRS, WIKILINK


def link_target(match: re.Match) -> tuple[str, str]:
    """(note name, link text) for a wikilink match: [[Folder/Note|Alias]] -> ("Note", "Alias")."""
    name = match.group(1).rsplit("/", 1)[-1].strip()
    return name, (match.group(2) or name).strip()


def wikilink_names(text: str) -> list[str]:
    """Note names linked from the text, in order of first appearance, without duplicates."""
    names: list[str] = []
    for match in WIKILINK.finditer(text):
        name, _ = link_target(match)
        if name and name not in names:
            names.append(name)
    return names


def link_wikilinks(text: str, urls: dict[str, str]) -> str:
    """Replace each wikilink with a site link if its note is in `urls` (keyed by lowercase name), else its text."""
    def replace(match: re.Match) -> str:
        name, label = link_target(match)
        url = urls.get(name.lower())
        if url is None:
            return label
        return f"[{label}]({{{{ '{url}' | relative_url }}}})"
    return WIKILINK.sub(replace, text)


def find_note(vault: Path, name: str) -> Path | None:
    """Find a note by file name anywhere in the vault, the way Obsidian resolves [[Name]].

    Old drafts (files or folders starting with `zz`) and Obsidian's own folders
    are skipped, so a link never resolves to one of them.
    """
    wanted = f"{name}.md".lower()
    for path in sorted(vault.rglob("*.md")):
        parts = path.relative_to(vault).parts
        if VAULT_SKIP_DIRS.intersection(parts) or any(part.lower().startswith("zz") for part in parts):
            continue
        if path.name.lower() == wanted:
            return path
    return None
