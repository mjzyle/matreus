import json
import shutil

import pytest
from fastapi.testclient import TestClient

from matreus.app.server import create_app
from matreus.app.settings import LocalSettings
from matreus.config import CAMPAIGNS_DIR, REPO_ROOT

PORT = 48123
TOKEN = "t" * 43
BASE = f"http://127.0.0.1:{PORT}"


@pytest.fixture
def campaigns_dir(tmp_path):
    """A copy of the sample campaign's config, so saving settings never touches the repo."""
    folder = tmp_path / "campaigns"
    shutil.copytree(CAMPAIGNS_DIR / "sample-campaign", folder / "sample-campaign")
    (folder / "sample-campaign" / "spell-pages-2024.yaml").write_text("Light: 1\n", encoding="utf-8")
    return folder


@pytest.fixture
def client(tmp_path, campaigns_dir, monkeypatch):
    monkeypatch.setenv("MATREUS_HOME", str(tmp_path / "home"))
    for name in ("SAMPLE_CAMPAIGN_VAULT_PATH", "SAMPLE_CAMPAIGN_SITE_REPO_PATH"):
        monkeypatch.delenv(name, raising=False)
    app = create_app(
        token=TOKEN, port=PORT, settings=LocalSettings(tmp_path / "settings.json"),
        campaigns_dir=campaigns_dir, static_dir=tmp_path / "no-ui",
    )
    with TestClient(app, base_url=BASE, headers={"X-Matreus-Token": TOKEN}) as client:
        yield client


# --- The guard -------------------------------------------------------------

def test_api_needs_the_token(client):
    assert client.get("/api/health").json() == {"app": "matreus", "status": "ok"}
    assert client.get("/api/health", headers={"X-Matreus-Token": ""}).status_code == 401
    assert client.get("/api/health", headers={"X-Matreus-Token": "t" * 42 + "x"}).status_code == 401
    assert client.get("/api/openapi.json", headers={"X-Matreus-Token": "nope"}).status_code == 401


def test_other_origins_and_hosts_are_refused(client):
    assert client.get("/api/health", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/health", headers={"Origin": "http://localhost:3000"}).status_code == 403
    assert client.get("/api/health", headers={"Origin": BASE}).status_code == 200
    # DNS rebinding: a hostile name that resolves to 127.0.0.1 still sends its own Host.
    assert client.get("/api/health", headers={"Host": f"evil.example:{PORT}"}).status_code == 403


def test_the_page_itself_needs_no_token_but_gets_strict_headers(client):
    response = client.get("/", headers={"X-Matreus-Token": ""})
    assert response.status_code == 200 and "Matreus" in response.text
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"


def test_a_short_token_is_refused():
    with pytest.raises(ValueError):
        create_app(token="short", port=PORT)


# --- Campaign settings -----------------------------------------------------

def test_campaign_list_and_settings(client):
    listing = client.get("/api/campaigns").json()
    assert listing["campaigns"] == [{"slug": "sample-campaign", "name": "The Lantern Road (sample)"}]

    settings = client.get("/api/campaigns/sample-campaign").json()
    assert settings["ready"] is True
    vault = next(loc for loc in settings["locations"] if loc["label"] == "Vault folder")
    assert vault["source"] == "default" and vault["exists"] is True
    assert settings["rulebooks"]["monsters"]["label"] == "MM 2025"
    assert settings["wiki"][0]["publish_sections"] == ["Backstory", "Campaign Notes"]
    assert client.get("/api/campaigns").json()["last"] == "sample-campaign"
    assert client.get("/api/campaigns/nope").status_code == 404


def test_locations_are_saved_locally_not_in_the_repo(client, campaigns_dir, tmp_path):
    vault = tmp_path / "My Vault & Notes"
    shutil.copytree(REPO_ROOT / "samples" / "sample-campaign" / "vault", vault)
    before = (campaigns_dir / "sample-campaign" / "campaign.yaml").read_text(encoding="utf-8")

    response = client.put("/api/campaigns/sample-campaign/locations", json={"values": {"SAMPLE_CAMPAIGN_VAULT_PATH": str(vault)}})
    assert response.status_code == 200
    location = next(loc for loc in response.json()["locations"] if loc["env"] == "SAMPLE_CAMPAIGN_VAULT_PATH")
    assert location["source"] == "app" and location["value"] == str(vault)
    assert (campaigns_dir / "sample-campaign" / "campaign.yaml").read_text(encoding="utf-8") == before
    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert saved["campaigns"]["sample-campaign"]["env"]["SAMPLE_CAMPAIGN_VAULT_PATH"] == str(vault)


@pytest.mark.parametrize("values, message", [
    ({"SOME_OTHER_VAR": "x"}, "isn't a location"),
    ({"SAMPLE_CAMPAIGN_VAULT_PATH": "relative/path"}, "not an existing folder"),
    ({"SAMPLE_CAMPAIGN_VAULT_PATH": "/does/not/exist"}, "not an existing folder"),
])
def test_bad_locations_are_refused(client, values, message):
    response = client.put("/api/campaigns/sample-campaign/locations", json={"values": values})
    assert response.status_code == 400 and message in response.json()["detail"]


def test_rulebooks_are_saved_to_campaign_yaml(client, campaigns_dir):
    choices = {
        "items": {"book": "DMG", "edition": "2014"},
        "spells": {"book": "PHB", "edition": "2024", "pages": "spell-pages-2024.yaml"},
        "monsters": {"book": "MM", "edition": "2014"},
    }
    response = client.put("/api/campaigns/sample-campaign/rulebooks", json={"choices": choices})
    assert response.status_code == 200
    assert response.json()["rulebooks"]["spells"]["label"] == "PHB 2024"
    assert "spell-pages-2024.yaml" in (campaigns_dir / "sample-campaign" / "campaign.yaml").read_text(encoding="utf-8")

    choices["spells"]["pages"] = "../../.env"
    response = client.put("/api/campaigns/sample-campaign/rulebooks", json={"choices": choices})
    assert response.status_code == 400 and "not a path" in response.json()["detail"]
    assert client.get("/api/rulebooks/catalog").json()["books"][2]["editions"] == ["2014", "2025"]


# --- Vault index -----------------------------------------------------------

def test_index_refresh_and_attention(client):
    result = client.post("/api/campaigns/sample-campaign/index/refresh").json()
    assert result["report"]["added"] == 18 and result["stats"]["wip"] == 1
    attention = client.get("/api/campaigns/sample-campaign/index/attention").json()
    assert attention["wip"] == ["Characters/Antagonists/Abbess Morwen.md"]
    assert "Places/Points of Interest/The Drowned Abbey.md" in attention["no_vault_only"]
    assert client.get("/api/campaigns/sample-campaign/index").json()["notes"] == 18


def test_folder_picker_needs_the_window(client):
    assert client.post("/api/native/pick-folder", json={}).status_code == 501
