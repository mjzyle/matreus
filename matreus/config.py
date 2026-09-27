"""Load a campaign's configuration: campaign.yaml plus machine-specific .env values."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
CAMPAIGNS_DIR = REPO_ROOT / "campaigns"
DEFAULT_CAMPAIGN = "shadow-of-dragons"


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


def load_campaign(slug: str = DEFAULT_CAMPAIGN) -> CampaignConfig:
    """Read campaigns/<slug>/campaign.yaml and resolve its `*_env` paths from .env."""
    load_dotenv(REPO_ROOT / ".env")
    campaign_dir = CAMPAIGNS_DIR / slug
    data = yaml.safe_load((campaign_dir / "campaign.yaml").read_text(encoding="utf-8"))

    vault_cfg = data["sources"]["obsidian_vault"]
    site_cfg = data["publishing"]["site_repo"]
    vault = _path_from_env(vault_cfg["path_env"])
    site_repo = _path_from_env(site_cfg["path_env"])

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
    )


def _path_from_env(name: str) -> Path:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is not set. Add it to .env (see .env.example).")
    path = Path(value)
    if not path.exists():
        raise RuntimeError(f"{name} points to a path that does not exist: {path}")
    return path
