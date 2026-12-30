"""Browser fixtures. Every page fails its test on script errors and failed requests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright

DEMO = os.environ.get("DEMO_URL", "http://localhost:8010")
EMPTY = os.environ.get("EMPTY_URL", "http://localhost:8011")
SCREENSHOTS = Path(__file__).parent / "screenshots"


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser):
    """Return a function which opens a URL and waits until its charts are drawn."""
    contexts = []
    problems: list[str] = []

    def _open(url: str, width: int = 1280, height: int = 900) -> Page:
        context = browser.new_context(
            viewport={"width": width, "height": height}, reduced_motion="reduce"
        )
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(15_000)
        page.on("pageerror", lambda error: problems.append(f"{url}: {error}"))
        page.on(
            "console",
            lambda msg: problems.append(f"{url}: {msg.text}") if msg.type == "error" else None,
        )
        page.goto(url, wait_until="load")
        page.wait_for_function(
            "[...document.querySelectorAll('.chart')]"
            ".every(c => c.querySelector('.main-svg, .ui-empty'))"
        )
        page.evaluate("document.fonts.ready.then(() => null)")
        return page

    yield _open
    for context in contexts:
        context.close()
    assert problems == []


@pytest.fixture
def shot():
    """Return a function which stores a screenshot of the whole scrollable page."""

    def _shot(page: Page, name: str) -> None:
        SCREENSHOTS.mkdir(exist_ok=True)
        size = page.viewport_size
        height = page.evaluate(
            "document.querySelector('.topbar').offsetHeight"
            " + document.querySelector('.content').scrollHeight"
        )
        page.set_viewport_size({"width": size["width"], "height": max(size["height"], height)})
        page.screenshot(path=SCREENSHOTS / f"{name}.png")
        page.set_viewport_size(size)

    return _shot
