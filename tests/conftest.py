import shutil
from pathlib import Path

import pytest

from matreus.config import REPO_ROOT, load_campaign

SAMPLE = REPO_ROOT / "samples" / "sample-campaign"


@pytest.fixture
def sample_campaign(tmp_path):
    """The bundled sample campaign, copied to a temp folder so a test can write to its site (and vault)."""
    vault, site = tmp_path / "vault", tmp_path / "site"
    shutil.copytree(SAMPLE / "vault", vault)
    shutil.copytree(SAMPLE / "site", site)
    env = {"SAMPLE_CAMPAIGN_VAULT_PATH": str(vault), "SAMPLE_CAMPAIGN_SITE_REPO_PATH": str(site)}
    return load_campaign("sample-campaign", env=env)


def vault_notes(vault: Path) -> dict[str, str]:
    """Every note in a vault, by vault-relative path."""
    return {path.relative_to(vault).as_posix(): path.read_text(encoding="utf-8") for path in vault.rglob("*.md")}
