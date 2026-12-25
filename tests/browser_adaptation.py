"""Run the adaptive demo and one reversible filter on all three screen sizes."""

import re
import browser_smoke as smoke
from playwright.sync_api import expect


def visit(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.set_default_timeout(26000)
    page.goto(url)

    def click(text):
        page.get_by_role("button", name=text, exact=True).first.click()
        page.wait_for_timeout(400)

    def check(name):
        page.evaluate("document.querySelector('[data-testid=stMain]').scrollTo(0,0)")
        smoke.check(page, width, name)

    page.get_by_text("See adaptation in action", exact=True).first.wait_for()
    smoke.click(page, "See adaptation in action")
    expect(page.locator(".vcard")).to_contain_text("Ranking reversal", timeout=23000)
    check("demo-campus")
    page.locator(".dm-live summary").click()
    expect(page.get_by_text(re.compile("Adaptation history"))).to_be_visible()
    page.locator(".dm-live summary").click()
    click("Daily sales")
    expect(page.locator(".live-facts")).to_contain_text(
        "120 consecutive days", timeout=15000
    )
    page.locator(".js-plotly-plot").first.wait_for()
    check("demo-sales")
    click("Course completion")
    expect(page.locator(".mix-result")).to_contain_text("Handout", timeout=15000)
    check("demo-courses")
    page.get_by_role("slider").first.press("Home")
    expect(page.locator(".mix-result")).to_contain_text("Video", timeout=12000)
    check("demo-mix")
    smoke.click(page, "End demo")
    page.get_by_text("Try the example", exact=True).first.wait_for()
    smoke.click(page, "Try the example")
    smoke.click(page, "Confirm columns and analyze")
    page.get_by_text("Show more", exact=True).wait_for()
    page.get_by_role("combobox", name="Keep groups").first.click()
    page.get_by_role("option", name="Email").first.click()
    page.keyboard.press("Escape")
    expect(page.locator(".live-facts")).to_contain_text("1,000 rows", timeout=16000)
    check("filtered")
    smoke.click(page, "Restore previous filters")
    expect(page.locator(".live-facts")).to_contain_text(
        "The ranking changes", timeout=15000
    )
    check("restored")
    page.close()


if __name__ == "__main__":
    smoke.visit = visit
    smoke.exports = lambda browser, url: None
    smoke.run()
