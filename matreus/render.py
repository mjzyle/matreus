"""Render an HTML page to a PNG (and optionally a PDF) with headless Chromium (via Playwright).

Cards and shop sheets are laid out in HTML and CSS, which handles text
wrapping, italics, fonts, and themes far better than drawing with Pillow.
This module is the one place that talks to the browser.

Pages can set `window.renderReport` (any JSON-able object) from a script once
they've finished laying out; `render_png` waits for it and returns it, so a page
can report things like "the text didn't fit".

Needs Chromium installed once per machine:

    .venv\\Scripts\\python -m playwright install chromium
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

INSTALL_HINT = "Chromium for Playwright isn't installed. Run: .venv\\Scripts\\python -m playwright install chromium"


def render_png(
    html: str,
    output: Path,
    width: int,
    height: int,
    timeout_ms: int = 15000,
    scale: float = 1,
    pdf: Path | None = None,
) -> dict:
    """Render `html` at width x height CSS pixels into `output`. Returns the page's renderReport.

    `scale` multiplies the PNG's resolution (2 = twice as sharp, for print).
    If `pdf` is given, the same page is also saved there as a single-page PDF
    the size of the viewport (96 CSS pixels per inch).

    The HTML is written to a temporary file and opened from disk, so it can load
    fonts and images by file:// URL.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="matreus-render-") as tmp:
        page_file = Path(tmp) / "page.html"
        page_file.write_text(html, encoding="utf-8")
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=scale)
                    page.goto(page_file.as_uri())
                    page.wait_for_function("window.renderReport !== undefined", timeout=timeout_ms)
                    report = page.evaluate("window.renderReport")
                    page.screenshot(path=str(output), full_page=False)
                    if pdf is not None:
                        pdf.parent.mkdir(parents=True, exist_ok=True)
                        page.emulate_media(media="screen")   # keep the on-screen look, not print styles
                        page.pdf(path=str(pdf), width=f"{width}px", height=f"{height}px",
                                 print_background=True, page_ranges="1")
                finally:
                    browser.close()
        except PlaywrightError as error:
            if "Executable doesn't exist" in str(error):
                raise RuntimeError(INSTALL_HINT) from error
            raise RuntimeError(f"Rendering failed: {error}") from error
    return report or {}


def browser_available() -> bool:
    """True if Playwright can launch Chromium on this machine (used to skip render tests)."""
    try:
        with sync_playwright() as playwright:
            playwright.chromium.launch().close()
        return True
    except Exception:  # noqa: BLE001 - a missing browser or broken driver both mean "can't render here"
        return False
