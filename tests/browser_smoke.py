"""Optional end-to-end check against a running local demo. Requires Playwright and Chrome."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def smoke():
    port = int(os.environ.get("CLOUDSCOPE_TEST_PORT", "8000"))
    base = f"http://127.0.0.1:{port}/"
    Path("data").mkdir(exist_ok=True)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda r: errors.append(r.url) if not r.url.startswith(base) else None,
        )
        page.goto(base)
        expect(page.locator("#mode")).to_have_text("Demo mode", timeout=5000)
        expect(page.locator(".metric").first).to_contain_text("128")
        assert page.locator(".metric strong").last.evaluate(
            "el => el.offsetHeight < 48"
        )
        page.screenshot(path="data/desktop.png", full_page=True)
        for width in (1100, 985, 768, 390, 360):
            page.set_viewport_size({"width": width, "height": 844})
            expect(page.locator(".plot")).to_be_visible()
            page.screenshot(path=f"data/preview-{width}.png", full_page=True)
            assert page.locator("body").evaluate(
                "el => el.scrollWidth <= innerWidth"
            ), width
        page.get_by_role("button", name="Toggle navigation").click()
        page.locator("nav").get_by_text("Scan history").click()
        page.locator("[data-snapshot]").nth(1).click()
        expect(page.get_by_text("Return to latest")).to_be_visible()
        page.get_by_text("Return to latest").click()
        expect(page.locator("#notice")).to_be_empty()
        page.set_viewport_size({"width": 1366, "height": 850})
        page.get_by_text("Live containers", exact=True).click()
        expect(page.locator("dialog a")).to_have_attribute(
            "href", "http://127.0.0.1:8010"
        )
        page.keyboard.press("Escape")
        page.locator("#period").select_option("7")
        page.locator("#region").select_option("us-east-1")
        expect(page.locator(".metric").first).to_contain_text("43")
        page.locator("#region").select_option("")
        page.locator(".metric").nth(2).click()
        expect(page.locator("tbody tr")).to_have_count(2)
        page.locator("tbody tr").nth(1).click()
        expect(page.locator("dialog")).to_contain_text("Event Viewer")
        page.keyboard.press("Escape")
        page.locator("#filter").select_option("savings")
        with page.expect_download() as info:
            page.get_by_text("Export CSV").click()
        content = Path(info.value.path()).read_text(encoding="utf-8-sig")
        assert len(content.splitlines()) == 14 and "Idle EC2 instance" in content
        page.keyboard.press("Control+k")
        page.locator("#lookup").fill("payments-api")
        page.locator(".match").first.click()
        expect(page.locator("dialog")).to_contain_text("journalctl")
        page.keyboard.press("Escape")
        page.locator("nav").get_by_text("Resources").click()
        page.locator("#filter").select_option("Elastic IP")
        page.get_by_text("Next").click()
        expect(page.locator("tbody tr")).to_have_count(2)
        page.get_by_text("Run scan").click()
        expect(page.locator("#toast")).to_contain_text("Scan complete")
        for case, total, count in [
            ("recovered", 128, 13),
            ("optimized", 115, 0),
            ("baseline", 128, 18),
        ]:
            page.locator("#mode").click()
            page.locator(f'[data-scenario="{case}"]').click()
            expect(page.locator(".metric strong").nth(1)).to_have_text(str(count))
            expect(page.locator(".metric strong").first).to_have_text(str(total))
        assert not errors, errors
        browser.close()
        print("Dashboard smoke test passed")


if __name__ == "__main__":
    smoke()
