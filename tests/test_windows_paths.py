"""Folder names like the DM's real ones: spaces, `&`, apostrophes, accents, a
OneDrive-style parent folder, and paths long enough to pass Windows' old
260-character limit. CI runs these on Windows as well as Linux, since Windows
is where the app ships.
"""

import os
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

from matreus.app.server import create_app
from matreus.app.settings import LocalSettings
from matreus.chapters import apply_plan, plan_chapter
from matreus.config import CAMPAIGNS_DIR, REPO_ROOT, load_campaign
from matreus.vault_index import VaultIndex

SAMPLE = REPO_ROOT / "samples" / "sample-campaign"
AWKWARD_PARENTS = [
    "OneDrive - Personal/Documents/D&D Notes",
    "Matt's Stuff/Campaigns & Lore",
    "Élan Vital/Café Notes",
]


def long_paths_enabled() -> bool:
    """On Windows, paths over 260 characters work only if LongPathsEnabled is set in the registry."""
    if sys.platform != "win32":
        return True
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem")
        return winreg.QueryValueEx(key, "LongPathsEnabled")[0] == 1
    except OSError:
        return False


def copy_sample(root):
    vault, site = root / "Obsidian Vault", root / "Site Repo"
    shutil.copytree(SAMPLE / "vault", vault)
    shutil.copytree(SAMPLE / "site", site)
    env = {"SAMPLE_CAMPAIGN_VAULT_PATH": str(vault), "SAMPLE_CAMPAIGN_SITE_REPO_PATH": str(site)}
    return load_campaign("sample-campaign", env=env)


@pytest.mark.parametrize("parent", AWKWARD_PARENTS)
def test_sync_and_index_under_awkward_folder_names(tmp_path, parent):
    campaign = copy_sample(tmp_path / parent)
    written = apply_plan(plan_chapter(campaign, 1))
    assert written and all(os.path.exists(path) for path in written)
    index = VaultIndex(campaign.vault, tmp_path / "index" / "sample.sqlite3")
    assert index.refresh().added == 18


def test_settings_accept_awkward_folder_names(tmp_path, monkeypatch):
    monkeypatch.setenv("MATREUS_HOME", str(tmp_path / "home"))
    vault = tmp_path / AWKWARD_PARENTS[0] / "Vault"
    shutil.copytree(SAMPLE / "vault", vault)
    campaigns = tmp_path / "campaigns"
    shutil.copytree(CAMPAIGNS_DIR / "sample-campaign", campaigns / "sample-campaign")
    token, port = "t" * 43, 48124
    app = create_app(token=token, port=port, settings=LocalSettings(tmp_path / "settings.json"), campaigns_dir=campaigns)
    with TestClient(app, base_url=f"http://127.0.0.1:{port}", headers={"X-Matreus-Token": token}) as client:
        response = client.put("/api/campaigns/sample-campaign/locations", json={"values": {"SAMPLE_CAMPAIGN_VAULT_PATH": str(vault)}})
        assert response.status_code == 200, response.text
        assert client.post("/api/campaigns/sample-campaign/index/refresh").json()["stats"]["notes"] == 18


def test_paths_past_260_characters(tmp_path):
    if not long_paths_enabled():
        pytest.xfail("Windows long paths are off on this machine (LongPathsEnabled); the app needs them for deep vaults")
    deep = tmp_path
    while len(str(deep)) < 280:
        deep = deep / "A Rather Long Folder Name & More"
    campaign = copy_sample(deep)
    assert len(str(campaign.vault / "Characters" / "Allies" / "Brother Aldous.md")) > 260
    written = apply_plan(plan_chapter(campaign, 1))
    assert written
    assert VaultIndex(campaign.vault, tmp_path / "index.sqlite3").refresh().added == 18
