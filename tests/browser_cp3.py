"""Real Chromium regression for capture capabilities (no model calls)."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8765")
p.add_argument("--executable")
p.add_argument("--output", type=Path, required=True)
args = p.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
report = {"checks": [], "console_errors": [], "mocked_live_status_only": True}


def verify(ok, name):
    if not ok:
        raise AssertionError(name)
    report["checks"].append(name)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=args.executable, headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--single-process"])
    ctx = browser.new_context(viewport={"width":1280,"height":900})
    page = ctx.new_page()
    page.on("pageerror", lambda e: report["console_errors"].append(str(e)))
    page.goto(args.url, wait_until="networkidle")
    verify(page.locator("#record").is_disabled(), "local mode record disabled")
    verify(page.locator("#upload").is_disabled(), "local mode upload disabled")
    verify("Type your note" in page.locator("#capture-mode").inner_text(), "explicit alternate typed route")
    page.locator("#transcript").fill("I need to submit the report today.")
    page.locator("#analyze").click()
    page.locator("#result").wait_for(state="visible")
    verify(page.locator("#record").is_disabled(), "after local draft record remains disabled")
    verify(page.locator("#upload").is_disabled(), "after local draft upload remains disabled")
    verify("LOCAL RULES" in page.locator("#source-label").inner_text(), "local provenance remains visible")
    page.set_viewport_size({"width":390,"height":844})
    page.evaluate("scrollTo(0,0)")
    page.wait_for_timeout(400)
    verify(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "mobile no horizontal overflow")
    page.screenshot(path=str(args.output/"mobile-fixed.png"))
    page.set_viewport_size({"width":1280,"height":900})
    page.route("**/api/status", lambda route: route.fulfill(
        json={"live_configured": True,"models":["saaras:v4","sarvam-105b","bulbul:v4-flash"]}))
    page.goto(args.url, wait_until="networkidle")
    verify(page.locator("#record").is_enabled(), "configured-live status enables record (status mocked)")
    verify(page.locator("#upload").is_enabled(), "configured-live status enables upload (status mocked)")
    verify("Record or upload" in page.locator("#capture-mode").inner_text(), "configured-live capture guidance")
    verify("live" in page.locator("#analyze").inner_text().lower(), "configured-live draft CTA")
    page.screenshot(path=str(args.output/"configured-live-status.png"))
    verify(not report["console_errors"], "no uncaught browser exceptions")
    ctx.close()
    browser.close()

report["passed"] = len(report["checks"])
(args.output / "browser-cp3-report.json").write_text(json.dumps(report, indent=2)+"\n")
print(json.dumps(report,indent=2))
