"""Test CloudScope Live. --drill runs a CPU test and restarts its designated worker."""

import argparse
import csv
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(drill):
    base = "http://127.0.0.1:8010"
    Path("data").mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(base)
        expect(page.locator("#services .Running")).to_have_count(2, timeout=30000)
        expect(page.locator("#chart svg")).to_be_visible()
        page.screenshot(path="data/live.png", full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path="data/live-mobile.png", full_page=True)
        assert page.locator("body").evaluate("el=>el.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1366, "height": 860})
        page.locator("#window").select_option("900")
        page.get_by_role("button", name="RAM", exact=True).click()
        expect(page.locator("#unit")).to_have_text("% of limit")
        page.get_by_role("button", name="Disk I/O").click()
        expect(page.locator("#unit")).to_have_text("KiB per second")
        with page.expect_download() as download:
            page.get_by_text("Export CSV").click()
        with Path(download.value.path()).open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        assert {row["service"] for row in rows} == {"console", "worker"}
        assert any(
            row["metric"] == "io" and row["window_seconds"] == "900" for row in rows
        )
        assert {row["source"] for row in rows} == {"snapshot", "history"}
        page.get_by_text("Test CPU").click(timeout=15000)
        page.get_by_text("Cancel").click()
        if drill:
            page.get_by_text("Test CPU").click()
            page.get_by_text("Start test").click()
            expect(page.locator("#progress")).to_contain_text(
                "extra batches", timeout=8000
            )
            expect(page.locator("#alerts")).to_contain_text(
                "CPU exceeded", timeout=35000
            )
            expect(page.locator("#alerts")).to_contain_text("Firing", timeout=18000)
            expect(page.locator("#progress")).to_contain_text(
                "CPU test finished", timeout=30000
            )
            expect(page.locator("#alerts")).to_contain_text(
                "No active alerts", timeout=20000
            )
            print("CPU alert fired and cleared", flush=True)
            page.get_by_text("Test recovery").click()
            page.get_by_text("Start test").click()
            expect(page.locator("#services .Down")).to_have_count(1, timeout=15000)
            expect(page.locator("#alerts")).to_contain_text("Firing", timeout=15000)
            page.screenshot(path="data/recovery.png", full_page=True)
            expect(page.locator("#progress")).to_contain_text(
                "Worker restarted", timeout=45000
            )
            expect(page.locator("#services .Running")).to_have_count(2)
            expect(page.locator("#alerts")).to_contain_text(
                "No active alerts", timeout=15000
            )
            print("Recovery alert fired and cleared", flush=True)
        with page.expect_popup() as link:
            page.get_by_text("Grafana", exact=True).click()
        grafana = link.value
        grafana.bring_to_front()
        grafana.set_viewport_size({"width": 1600, "height": 1250})
        grafana.wait_for_load_state("domcontentloaded")
        expect(grafana.get_by_text("Healthy services", exact=True).first).to_be_visible(
            timeout=30000
        )
        expect(grafana.get_by_text("Worker restarts", exact=True).first).to_be_visible()
        grafana.mouse.move(1400, 42)
        grafana.wait_for_timeout(3500)
        grafana.screenshot(path="data/grafana.png")
        print(grafana.locator("body").inner_text()[:550])
        assert not errors, errors
        browser.close()
        print("Live monitor browser checks passed")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--drill", action="store_true")
    check(args.parse_args().drill)
