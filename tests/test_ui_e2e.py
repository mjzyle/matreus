"""End-to-end tests: the real server and the built UI, in headless Chromium.

These stand in for the desktop window, which a container can't show. They run
the same server the app runs, on a free 127.0.0.1 port, against a copy of the
sample campaign, and click through the UI the way the DM would. Each test saves
a screenshot to test-artifacts/screenshots/ so a change to a screen can be
looked at without opening the app.

They need the UI built (`npm run build` in ui/) and Playwright's Chromium.
Without either they skip, except under MATREUS_STRICT=1 (dev container, CI).
"""

import secrets
import shutil
import threading
import time
from pathlib import Path

import pytest
import yaml

from matreus.app.server import STATIC_DIR, bind_loopback, create_app, make_server
from matreus.app.settings import LocalSettings
from matreus.config import CAMPAIGNS_DIR, REPO_ROOT
from matreus.render import browser_available

SCREENSHOTS = REPO_ROOT / "test-artifacts" / "screenshots"

pytestmark = [
    pytest.mark.skipif(not (STATIC_DIR / "index.html").is_file(), reason="UI not built: run `npm run build` in ui/"),
    pytest.mark.skipif(not browser_available(), reason="Chromium for Playwright isn't installed"),
]


@pytest.fixture
def server(tmp_path, monkeypatch):
    """matreus-server on a free port, with its own settings, data folder, and campaigns copy."""
    monkeypatch.setenv("MATREUS_HOME", str(tmp_path / "home"))
    for name in ("SAMPLE_CAMPAIGN_VAULT_PATH", "SAMPLE_CAMPAIGN_SITE_REPO_PATH"):
        monkeypatch.delenv(name, raising=False)
    campaigns = tmp_path / "campaigns"
    shutil.copytree(CAMPAIGNS_DIR / "sample-campaign", campaigns / "sample-campaign")

    token = secrets.token_urlsafe(32)
    sock = bind_loopback()
    port = sock.getsockname()[1]
    app = create_app(token=token, port=port, settings=LocalSettings(tmp_path / "settings.json"), campaigns_dir=campaigns)
    uvicorn_server = make_server(app)
    thread = threading.Thread(target=uvicorn_server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not uvicorn_server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert uvicorn_server.started, "server didn't start"
    yield {"base": f"http://127.0.0.1:{port}", "token": token, "campaigns": campaigns}
    uvicorn_server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def page():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        errors = []
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.expected_errors = []   # a test that provokes an error response lists it here
        yield page
        browser.close()
        unexpected = [e for e in errors if not any(expected in e for expected in page.expected_errors)]
        assert unexpected == [], f"Errors in the browser console: {unexpected}"


def screenshot(page, name: str) -> Path:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOTS / f"{name}.png"
    page.screenshot(path=str(path), full_page=True)
    return path


def open_app(page, server):
    page.goto(f"{server['base']}/#token={server['token']}")
    page.get_by_text("Locations on this computer").wait_for()


def test_settings_screen_opens_with_the_launch_token(server, page):
    open_app(page, server)
    assert "token=" not in page.url          # the token is taken out of the address bar
    assert Path(page.get_by_label("Vault folder").input_value()) == REPO_ROOT / "samples" / "sample-campaign" / "vault"
    assert page.get_by_text("bundled sample").count() == 2
    assert page.get_by_role("combobox", name="Campaign").input_value() == "The Lantern Road (sample)"
    screenshot(page, "settings")

    page.reload()                            # still works after a reload, without the token in the URL
    page.get_by_text("Locations on this computer").wait_for()


def test_without_the_token_the_ui_asks_for_the_app(server, page):
    page.goto(server["base"] + "/")
    page.get_by_text("needs the app's launch token").wait_for()
    screenshot(page, "no-token")


def test_change_a_rulebook_edition(server, page):
    open_app(page, server)
    page.get_by_role("combobox", name="Spells edition").click()
    page.get_by_role("option", name="2014").click()
    page.get_by_role("button", name="Save rulebooks").click()
    page.get_by_text("Saved to campaign.yaml.").wait_for()
    screenshot(page, "rulebooks-saved")

    saved = yaml.safe_load((server["campaigns"] / "sample-campaign" / "campaign.yaml").read_text(encoding="utf-8"))
    assert saved["rulebooks"]["spells"] == {"book": "PHB", "edition": "2014"}


def test_save_a_folder_location(server, page, tmp_path):
    folder = tmp_path / "My Vault & Notes"     # spaces and & like the real vault path
    shutil.copytree(REPO_ROOT / "samples" / "sample-campaign" / "vault", folder)
    open_app(page, server)
    page.get_by_label("Vault folder").fill(str(folder))
    page.get_by_role("button", name="Save locations").click()
    page.get_by_text("Saved on this computer.").wait_for()
    assert page.get_by_text("set in the app").count() == 1


def test_a_bad_folder_is_refused(server, page):
    page.expected_errors.append("status of 400")   # the server refusing the folder is the point
    open_app(page, server)
    field = page.get_by_label("Vault folder")
    field.fill("/no/such/folder")
    page.get_by_role("button", name="Save locations").click()
    page.get_by_text("not an existing folder").wait_for()
    screenshot(page, "bad-folder")


def test_vault_index_lists_notes_that_need_attention(server, page):
    open_app(page, server)
    page.get_by_role("tab", name="Vault index").click()
    page.get_by_text("Characters/Antagonists/Abbess Morwen.md").wait_for()
    assert page.get_by_text("Places/Points of Interest/The Drowned Abbey.md").is_visible()
    screenshot(page, "vault-index")
