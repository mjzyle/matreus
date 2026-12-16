"""Load a campaign's configuration: campaign.yaml plus machine-specific .env values."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

from matreus.rulebooks import parse_rulebooks

REPO_ROOT = Path(__file__).resolve().parent.parent
CAMPAIGNS_DIR = REPO_ROOT / "campaigns"
DEFAULT_CAMPAIGN = "shadow-of-dragons"


@dataclass
class WikiCategory:
    """A vault folder published as a site collection, e.g. Party/ -> docs/_party/."""
    name: str
    vault_dir: Path             # notes inside the vault
    site_dir: Path              # collection folder inside the site repo
    publish_details: list[str]  # infobox fields (`>Race: Elf`) that may be published
    publish_sections: list[str] # `## ` sections that may be published
    player_sections: list[str] = field(default_factory=list)  # sections written by players
    player_label: str = ""            # label on the card those sections are shown on
    ai_sections: list[str] = field(default_factory=list)  # sections drafted by AI (e.g. Campaign Notes)
    ai_note: str = ""                 # callout shown above those sections
    landing_note: str | None = None   # vault note that becomes the category's landing page
    landing_file: Path | None = None  # where that landing page goes in the site repo
    publish_taglines: bool = False    # publish unlabelled infobox lines (`>*Lady of Ashenford*`)


@dataclass
class LinkedPages:
    """Wiki notes published only because a chapter links to them, e.g. an NPC or a city.

    They have no menu or landing page: a reader reaches them by following a link
    in the story. Everything above a note's Vault-only line is published.
    """
    site_dir: Path              # collection folder inside the site repo
    url: str                    # URL path the collection is served at, e.g. /wiki
    exclude_dirs: list[str] = field(default_factory=list)  # vault folders never published this way
    ai_sections: list[str] = field(default_factory=list)
    ai_note: str = ""


@dataclass
class Mechanics:
    """Vault folders for game-mechanics content: magic items, shops, and the item ledger."""
    items_dir: Path    # one note per item
    art_dir: Path      # item artwork, added by hand
    cards_dir: Path    # rendered item cards
    shops_dir: Path    # one note per shop
    ledger_note: Path  # tracks offered / claimed / attuned items


@dataclass
class Rulebooks:
    """Which edition of each core rulebook the campaign uses, as cited on cards (e.g. "PHB 2014")."""
    dmg: str = "DMG"
    phb: str = "PHB"
    mm: str = "MM"
    spell_pages: dict[str, int] = field(default_factory=dict)     # spell name -> PHB page
    creature_pages: dict[str, int] = field(default_factory=dict)  # creature name -> MM page


@dataclass
class CampaignConfig:
    name: str
    slug: str
    vault: Path             # Obsidian vault root
    story_dir: Path         # chapter notes inside the vault
    site_repo: Path         # local clone of the publishing site
    chapters_dir: Path      # chapter markdown inside the site repo
    images_dir: Path        # chapter images inside the site repo
    images_url: str         # URL path for images_dir, as used in front matter
    style_guide: Path       # the campaign's publishing style reference
    wiki: dict[str, WikiCategory] = field(default_factory=dict)
    mechanics: Mechanics | None = None
    rulebooks: Rulebooks = field(default_factory=Rulebooks)
    handouts_dir: Path | None = None   # player handouts, one note each
    home_note: Path | None = None      # vault note that becomes the site's home page
    home_file: Path | None = None      # the home page inside the site repo
    home_footer_file: Path | None = None  # data file for the site footer, from the home note's Site Footer section
    linked_pages: LinkedPages | None = None


def list_campaigns(campaigns_dir: Path = CAMPAIGNS_DIR) -> list[str]:
    """Slugs of every campaign with a campaign.yaml, sorted."""
    return sorted(path.parent.name for path in campaigns_dir.glob("*/campaign.yaml"))


def read_campaign_yaml(slug: str, campaigns_dir: Path = CAMPAIGNS_DIR) -> dict:
    """The raw campaign.yaml, without resolving any paths. Raises FileNotFoundError for an unknown slug."""
    if slug not in list_campaigns(campaigns_dir):
        raise FileNotFoundError(f"No campaign named '{slug}' in {campaigns_dir.name}/")
    return yaml.safe_load((campaigns_dir / slug / "campaign.yaml").read_text(encoding="utf-8")) or {}


def load_campaign(
    slug: str = DEFAULT_CAMPAIGN, env: Mapping[str, str] | None = None, campaigns_dir: Path = CAMPAIGNS_DIR,
) -> CampaignConfig:
    """Read campaigns/<slug>/campaign.yaml and resolve its `*_env` paths.

    Values come from `env` first (the desktop app's local settings), then the
    process environment and .env (the CLI tools).
    """
    load_dotenv(REPO_ROOT / ".env")
    campaign_dir = campaigns_dir / slug
    data = read_campaign_yaml(slug, campaigns_dir)

    vault_cfg = data["sources"]["obsidian_vault"]
    site_cfg = data["publishing"]["site_repo"]
    vault = _path_from_env(vault_cfg["path_env"], env, vault_cfg.get("default_path"))
    site_repo = _path_from_env(site_cfg["path_env"], env, site_cfg.get("default_path"))

    return CampaignConfig(
        name=data["name"],
        slug=data["slug"],
        vault=vault,
        story_dir=vault / vault_cfg["story_dir"],
        site_repo=site_repo,
        chapters_dir=site_repo / site_cfg["chapters_dir"],
        images_dir=site_repo / site_cfg["images_dir"],
        images_url=site_cfg["images_url"],
        style_guide=campaign_dir / "style-guide.md",
        wiki={
            name: WikiCategory(
                name=name,
                vault_dir=vault / category["vault_dir"],
                site_dir=site_repo / category["site_dir"],
                publish_details=list(category.get("publish_details") or []),
                publish_sections=list(category.get("publish_sections") or []),
                player_sections=list(category.get("player_sections") or []),
                player_label=category.get("player_label") or "",
                ai_sections=list(category.get("ai_sections") or []),
                ai_note=category.get("ai_note") or "",
                landing_note=category.get("landing_note"),
                landing_file=site_repo / category["landing_file"] if category.get("landing_file") else None,
            )
            for name, category in (data.get("wiki") or {}).items()
        },
        mechanics=_mechanics(vault, data.get("mechanics")),
        rulebooks=_rulebooks(campaign_dir, data.get("rulebooks")),
        handouts_dir=vault / data["handouts"]["dir"] if data.get("handouts") else None,
        home_note=vault / data["home"]["note"] if data.get("home") else None,
        home_file=site_repo / data["home"]["site_file"] if data.get("home") else None,
        home_footer_file=(
            site_repo / data["home"]["footer_file"] if (data.get("home") or {}).get("footer_file") else None
        ),
        linked_pages=_linked_pages(site_repo, data.get("linked_pages")),
    )


def _linked_pages(site_repo: Path, section: dict | None) -> LinkedPages | None:
    if not section:
        return None
    return LinkedPages(
        site_dir=site_repo / section["site_dir"],
        url=section["url"].rstrip("/"),
        exclude_dirs=list(section.get("exclude_dirs") or []),
        ai_sections=list(section.get("ai_sections") or []),
        ai_note=section.get("ai_note") or "",
    )


def _rulebooks(campaign_dir: Path, section: dict | None) -> Rulebooks:
    """Labels and page lookups for the books the campaign chose (see matreus/rulebooks.py)."""
    if not section:
        return Rulebooks()
    choices = parse_rulebooks(section)

    def pages(file_name: str | None) -> dict[str, int]:
        if not file_name:
            return {}
        data = yaml.safe_load((campaign_dir / file_name).read_text(encoding="utf-8")) or {}
        return {str(name): int(page) for name, page in data.items()}

    return Rulebooks(
        dmg=choices["items"].label,
        phb=choices["spells"].label,
        mm=choices["monsters"].label,
        spell_pages=pages(choices["spells"].pages),
        creature_pages=pages(choices["monsters"].pages),
    )


def _mechanics(vault: Path, section: dict | None) -> Mechanics | None:
    if not section:
        return None
    return Mechanics(
        items_dir=vault / section["items_dir"],
        art_dir=vault / section["art_dir"],
        cards_dir=vault / section["cards_dir"],
        shops_dir=vault / section["shops_dir"],
        ledger_note=vault / section["ledger_note"],
    )


def _path_from_env(name: str, env: Mapping[str, str] | None = None, default_path: str | None = None) -> Path:
    """Resolve a `*_env` key. `default_path` (relative to the repo) is only for the bundled sample campaign."""
    value = (env or {}).get(name) or os.environ.get(name)
    if not value and default_path:
        value = str(REPO_ROOT / default_path)
    if not value:
        raise RuntimeError(
            f"Environment variable {name} is not set. Add it to .env (see .env.example), or set it in the app's settings."
        )
    path = Path(value)
    if not path.exists():
        raise RuntimeError(f"{name} points to a path that does not exist: {path}")
    return path
