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


def pytest_sessionfinish(session, exitstatus):
    """With MATREUS_STRICT=1 (the dev container and CI), a skipped test fails the run.

    Render and UI tests skip on a machine without Chromium or a UI build. In the
    dev container both are always there, so a skip there means something broke.
    """
    import os

    if os.environ.get("MATREUS_STRICT") != "1" or exitstatus != 0:
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    skipped = reporter.stats.get("skipped", []) if reporter else []
    if skipped:
        reporter.write_line(f"MATREUS_STRICT: {len(skipped)} test(s) skipped; failing the run.", red=True)
        session.exitstatus = 1
