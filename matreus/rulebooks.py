"""Which rulebook, and which edition, a campaign uses for each kind of rule.

Campaigns mix editions. Shadow of Dragons uses the 2024 Dungeon Master's Guide
for magic items but the 2014 Player's Handbook and Monster Manual for spells and
monsters. Cards and agents cite whichever book a rule actually comes from, so
the choice is made per kind of rule, under `rulebooks:` in campaign.yaml:

    rulebooks:
      items:    {book: DMG, edition: "2024"}
      spells:   {book: PHB, edition: "2014", pages: spell-pages.yaml}
      monsters: {book: MM, edition: "2014", pages: creature-pages.yaml}

`pages` names a lookup file (name -> page) in the campaign folder, for that
book and edition. Switching editions means pointing at a different file.

The older form (`dmg: DMG 2024`, `phb: ...`, `spell_pages: ...`) is still read.

    >>> choices = parse_rulebooks({"dmg": "DMG 2024", "phb": "PHB 2014", "spell_pages": "spells.yaml"})
    >>> choices["items"].label, choices["spells"].label, choices["spells"].pages
    ('DMG 2024', 'PHB 2014', 'spells.yaml')
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

# Kinds of rules a campaign picks a book for, and the book each one defaults to.
RULE_KINDS = {
    "items": ("Magic items", "DMG"),
    "spells": ("Spells", "PHB"),
    "monsters": ("Monsters", "MM"),
}
# The core rulebooks and the editions the app knows about.
BOOKS = {
    "DMG": ("Dungeon Master's Guide", ["2014", "2024"]),
    "PHB": ("Player's Handbook", ["2014", "2024"]),
    "MM": ("Monster Manual", ["2014", "2025"]),
}
# A page lookup is a plain file name in the campaign folder: no folders, no `..`.
PAGES_FILE = re.compile(r"^[\w][\w .-]*\.ya?ml$")
# The legacy keys: rule kind -> (label key, pages key).
LEGACY_KEYS = {"items": ("dmg", None), "spells": ("phb", "spell_pages"), "monsters": ("mm", "creature_pages")}


@dataclass
class RulebookChoice:
    book: str                 # e.g. "PHB"
    edition: str = ""         # e.g. "2014"; empty if unknown
    pages: str | None = None  # page lookup file in the campaign folder

    @property
    def label(self) -> str:
        """How cards cite the book, e.g. "PHB 2014"."""
        return f"{self.book} {self.edition}".strip()


def parse_rulebooks(section: dict | None) -> dict[str, RulebookChoice]:
    """The `rulebooks:` section as one choice per kind of rule, in either the new or the legacy form."""
    section = section or {}
    choices = {}
    for kind, (_, default_book) in RULE_KINDS.items():
        entry = section.get(kind)
        if isinstance(entry, dict):
            choices[kind] = RulebookChoice(
                book=str(entry.get("book") or default_book),
                edition=str(entry.get("edition") or ""),
                pages=entry.get("pages"),
            )
            continue
        label_key, pages_key = LEGACY_KEYS[kind]
        book, _, edition = str(section.get(label_key) or default_book).partition(" ")
        choices[kind] = RulebookChoice(book=book, edition=edition, pages=section.get(pages_key) if pages_key else None)
    return choices


def validate_choice(kind: str, choice: RulebookChoice, campaign_dir: Path) -> list[str]:
    """Problems with a choice made in the settings screen; empty if it's fine to save."""
    problems = []
    if kind not in RULE_KINDS:
        return [f"Unknown kind of rule: {kind}"]
    if choice.book not in BOOKS:
        problems.append(f"{kind}: unknown book '{choice.book}' (known: {', '.join(BOOKS)})")
    elif choice.edition not in BOOKS[choice.book][1]:
        problems.append(f"{kind}: {choice.book} has no '{choice.edition}' edition (known: {', '.join(BOOKS[choice.book][1])})")
    if choice.pages:
        # Only a bare file name, so a settings form can never point the tools outside the campaign folder.
        if not PAGES_FILE.match(choice.pages):
            problems.append(f"{kind}: page lookup must be a .yaml file name in the campaign folder, not a path")
        elif not (campaign_dir / choice.pages).is_file():
            problems.append(f"{kind}: no page lookup file named {choice.pages} in the campaign folder")
    return problems


def save_rulebooks(campaign_yaml: Path, choices: dict[str, RulebookChoice]) -> None:
    """Write the choices into campaign.yaml, keeping every other line and comment as it was.

    Raises ValueError if any choice is invalid; nothing is written then.
    """
    from ruamel.yaml import YAML   # round-trip YAML keeps comments, unlike PyYAML

    problems = [p for kind, choice in choices.items() for p in validate_choice(kind, choice, campaign_yaml.parent)]
    if problems:
        raise ValueError("; ".join(problems))

    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    data = yaml.load(campaign_yaml.read_text(encoding="utf-8"))
    section = data.get("rulebooks")
    if section is None:
        data["rulebooks"] = section = {}
    for key in ("dmg", "phb", "mm", "spell_pages", "creature_pages"):   # retire the legacy form
        section.pop(key, None)
    for kind in RULE_KINDS:
        if kind not in choices:
            continue
        entry = {key: value for key, value in asdict(choices[kind]).items() if value}
        if kind in section and isinstance(section[kind], dict):
            section[kind].clear()
            section[kind].update(entry)
        else:
            section[kind] = entry
    with campaign_yaml.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(data, handle)


def catalog() -> dict:
    """The kinds of rules and the books and editions the settings screen offers."""
    return {
        "kinds": [{"kind": kind, "label": label, "default_book": book} for kind, (label, book) in RULE_KINDS.items()],
        "books": [{"book": book, "title": title, "editions": editions} for book, (title, editions) in BOOKS.items()],
    }
