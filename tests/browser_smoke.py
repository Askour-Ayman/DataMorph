"""Optional Chromium check. Run from the project root after installing Playwright."""

import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright


def check(page, width, name):
    page.wait_for_timeout(400)
    assert not page.locator('[data-testid="stException"]').count()
    assert page.evaluate(
        """() => [document.documentElement,...document.querySelectorAll('[data-testid=stMain],[data-testid=stMainBlockContainer]')].every(e=>e.scrollWidth<=e.clientWidth+1)"""
    ), (width, name)
    if os.getenv("DM_SHOTS"):
        page.screenshot(path=str(Path(os.environ["DM_SHOTS"]) / f"{width}-{name}.png"))
    print(width, name, "OK", flush=True)


def click(page, label):
    page.get_by_text(label, exact=True).first.click()
    page.wait_for_timeout(370)


def visit(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.set_default_timeout(22000)
    page.goto(url)
    page.get_by_text("Try the example", exact=True).first.wait_for()
    check(page, width, "home")
    if width == 1366:
        click(page, "SMS moves ahead")
    click(page, "Try the example")
    page.get_by_text("Confirm columns and analyze", exact=True).wait_for()
    check(page, width, "review")
    click(page, "Confirm columns and analyze")
    page.get_by_text("Show more", exact=True).wait_for()
    page.locator(".js-plotly-plot").first.wait_for()
    assert "78%" in page.locator(".heading").inner_text()
    check(page, width, "analyze")
    if width == 1366:
        click(page, "Expert")
        page.get_by_text("Measure diagnostics", exact=True).first.wait_for()
    click(page, "See why it flipped")
    page.get_by_text(re.compile("Ranking reversal")).first.wait_for()
    check(page, width, "compare")
    if width == 1366:
        assert "You called it" in page.locator(".vcard").inner_text()
        assert (
            page.get_by_text("Expert", exact=True)
            .first.locator("xpath=ancestor::button")
            .get_attribute("aria-checked")
            == "true"
        )
    click(page, "Test a prediction")
    page.get_by_text("Train and check", exact=True).first.wait_for()
    click(page, "Train and check")
    page.get_by_text("Try a new case", exact=True).first.wait_for()
    check(page, width, "predict")
    assert "20% less error than a simple guess" in page.locator(".heading").inner_text()
    assert not page.get_by_text("Model error", exact=True).first.is_visible()
    click(page, "Test details")
    page.get_by_text("Model error", exact=True).first.wait_for()
    page.close()


def exports(browser, url):
    first = browser.new_page()
    second = browser.new_page()
    for p in (first, second):
        p.goto(url)
        p.get_by_text("Try the example", exact=True).first.wait_for()
    first.locator("input[type=file]").first.set_input_files("examples/sales.csv")
    click(first, "Check my file")
    click(first, "Confirm columns and analyze")
    first.get_by_text("Show more", exact=True).wait_for()
    first.locator("[data-testid=stMain]").get_by_text(
        "Exports", exact=True
    ).first.click()
    click(first, "Prepare downloads")
    for label, fragment in [
        ("Download clean CSV", b"sales_mad"),
        ("Download report", b'lang="en"'),
    ]:
        with first.expect_download() as result:
            click(first, label)
        assert fragment in result.value.path().read_bytes()
    assert not second.get_by_text("Download clean CSV", exact=True).count()
    assert "sales.csv" not in second.locator("body").inner_text()
    assert (
        "Shared export storage is disabled"
        in second.locator("[data-testid=stSidebar]").text_content()
    )
    for p in (first, second):
        p.close()
    print("Web downloads and independent sessions OK", flush=True)


def run():
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    folder = Path("exports")
    before = set(folder.glob("*"))
    env = dict(os.environ, DATAMORPH_LOCAL="0")
    with tempfile.TemporaryFile() as log:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.address=127.0.0.1",
                f"--server.port={port}",
                "--server.headless=true",
            ],
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen(url, timeout=1) as r:
                        if r.status == 200:
                            break
                except OSError:
                    time.sleep(0.25)
            else:
                raise RuntimeError(
                    "Start Streamlit from the project folder to check the launch error."
                )
            with sync_playwright() as pl:
                browser = pl.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH") or None
                )
                for width in (1366, 390, 320):
                    visit(browser, url, width)
                exports(browser, url)
                browser.close()
            assert set(folder.glob("*")) == before
        finally:
            server.terminate()
            server.wait(timeout=15)


if __name__ == "__main__":
    run()
