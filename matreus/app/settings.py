"""The app's local settings: machine-specific values that must never be committed.

The CLI tools read a campaign's paths from .env. The app keeps the same values
(keyed by the same env var names, e.g. SHADOW_OF_DRAGONS_VAULT_PATH) in a JSON
file in the user's settings folder, so the DM can pick folders in the app
instead of editing .env. campaign.yaml only ever holds the env var *names*.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from matreus.app.paths import settings_dir
from matreus.config import REPO_ROOT

# Friendly labels for the `*_env` keys campaign.yaml uses.
LOCATION_LABELS = {
    ("sources", "obsidian_vault", "path_env"): ("Vault folder", "folder"),
    ("publishing", "site_repo", "path_env"): ("Site repo folder", "folder"),
    ("publishing", "site_repo", "remote_env"): ("Site repo remote", "text"),
}


@dataclass
class Location:
    env: str                # env var name from campaign.yaml
    label: str
    kind: str               # "folder" or "text"
    value: str | None
    source: str             # "app", "env" (.env or the environment), "default" (bundled sample), or "unset"
    exists: bool | None     # for folders: does it exist on this machine


def campaign_locations(data: dict) -> list[tuple[tuple[str, ...], str, str | None]]:
    """(key path, env var name, default_path) for every `*_env` key in a campaign.yaml."""
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key.endswith("_env") and isinstance(value, str):
                    found.append((path + (key,), value, node.get("default_path") if key == "path_env" else None))
                else:
                    walk(value, path + (key,))
    walk(data, ())
    return found


class LocalSettings:
    """settings.json in the settings folder. Read on every call, so two windows never disagree for long."""

    def __init__(self, path: Path | None = None):
        self.path = path or settings_dir() / "settings.json"

    def load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(temp, self.path)   # atomic: a crash never leaves half a file

    def env_for(self, slug: str) -> dict[str, str]:
        return dict(self.load().get("campaigns", {}).get(slug, {}).get("env", {}))

    def set_env(self, slug: str, values: dict[str, str | None]) -> None:
        data = self.load()
        env = data.setdefault("campaigns", {}).setdefault(slug, {}).setdefault("env", {})
        for name, value in values.items():
            if value:
                env[name] = value
            else:
                env.pop(name, None)
        self.save(data)

    def last_campaign(self) -> str | None:
        return self.load().get("last_campaign")

    def set_last_campaign(self, slug: str) -> None:
        data = self.load()
        data["last_campaign"] = slug
        self.save(data)


def describe_locations(data: dict, app_env: dict[str, str]) -> list[Location]:
    """Each location a campaign needs, where its value comes from, and whether it exists here."""
    dotenv = {k: v for k, v in dotenv_values(REPO_ROOT / ".env").items() if v}
    locations = []
    for key_path, env_name, default_path in campaign_locations(data):
        label, kind = LOCATION_LABELS.get(key_path, (env_name, "folder" if key_path[-1] == "path_env" else "text"))
        if app_env.get(env_name):
            value, source = app_env[env_name], "app"
        elif os.environ.get(env_name) or dotenv.get(env_name):
            value, source = os.environ.get(env_name) or dotenv.get(env_name), "env"
        elif default_path:
            value, source = str(REPO_ROOT / default_path), "default"
        else:
            value, source = None, "unset"
        exists = Path(value).is_dir() if (kind == "folder" and value) else None
        locations.append(Location(env_name, label, kind, value, source, exists))
    return locations
