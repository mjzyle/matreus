"""mise.toml pins the Python and Node used for development (docs/setup.md).
CI and the dev container install their own copies, so these tests keep all
three on the same versions."""

import re
import sys

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10 has no tomllib; read the two lines we need instead.
    tomllib = None

from matreus.config import REPO_ROOT

MISE_TOML = REPO_ROOT / "mise.toml"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"
DOCKERFILE = REPO_ROOT / ".devcontainer" / "Dockerfile"


def mise_tools() -> dict:
    text = MISE_TOML.read_text(encoding="utf-8")
    if tomllib:
        return tomllib.loads(text)["tools"]
    tools_section = text.split("[tools]", 1)[1]
    return dict(re.findall(r'^(\w+)\s*=\s*"([^"]+)"', tools_section, re.MULTILINE))


def test_python_matches_the_windows_ci_job():
    ci = CI_YML.read_text(encoding="utf-8")
    assert f'python-version: "{mise_tools()["python"]}"' in ci


def test_node_matches_ci_and_the_dev_container():
    node = mise_tools()["node"]
    assert f'node-version: "{node}"' in CI_YML.read_text(encoding="utf-8")
    assert f"ARG NODE_VERSION={node}" in DOCKERFILE.read_text(encoding="utf-8")


def test_mise_toml_needs_no_trust():
    """Only min_version and plain [tools] versions: mise loads that without a
    trust prompt, because nothing in it can run code (docs/setup.md)."""
    text = MISE_TOML.read_text(encoding="utf-8")
    tables = re.findall(r"^\s*\[([^\]]+)\]", text, re.MULTILINE)
    assert tables == ["tools"]
    assert "{{" not in text and "{%" not in text
    assert all(isinstance(version, str) for version in mise_tools().values())
