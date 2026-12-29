"""Real Chromium UI smoke and visual evidence; run against a local VAANI server.

python tests/browser_v2.py --url http://127.0.0.1:8765 --executable /tmp/chromium
Requires playwright, plus an installed Chromium or its bundled browser.
"""
import argparse
import json
import pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8765")
parser.add_argument("--executable")
parser.add_argument("--output", type=pathlib.Path, default=ROOT/"evaluation/browser")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
report = {"browser":None,"viewports":[],"checks":[],"console_errors":[]}

def verify(condition, name):
    assert condition, name
    report["checks"].append(name)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=args.executable, headless=True,
                                args=["--no-sandbox","--disable-dev-shm-usage","--single-process"])
    report["browser"] = browser.version
    page = browser.new_page(viewport={"width":1440,"height":900},device_scale_factor=1, accept_downloads=True)
    page.on("pageerror",lambda e: report["console_errors"].append(str(e)))
    page.on("console",lambda e: report["console_errors"].append(e.text) if e.type=="error" else None)
    page.goto(args.url,wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    verify(page.locator("#connection").inner_text().startswith("Local draft"),"keyless status is explicit")
    page.screenshot(path=str(args.output/"desktop-empty.png"))
    page.locator('[data-sample="english"]').click()
    page.locator("#preview").click()
    page.locator("#result").wait_for(state="visible")
    verify("NOT LIVE" in page.locator("#source-label").inner_text(),"fixture provenance")
    verify(page.locator("#tasks article").count()==3,"fixture rendered three actions")
    verify(page.locator(".ledger-row.action").count()==3,"three evidence ledger rows")
    verify(page.locator(".ledger-row.withheld").count()>=1,"hypothetical source withheld")
    verify(page.evaluate('document.documentElement.scrollWidth === innerWidth'),"desktop no horizontal overflow")
    page.screenshot(path=str(args.output/"desktop-review.png"))
    page.screenshot(path=str(args.output/"desktop-full.png"), full_page=True)
    report["viewports"].append({"width":1440,"height":900,"screenshot":"desktop-review.png"})
    page.locator(".task-evidence button").first.click()
    verify(page.locator(".ledger-row.highlighted").count()==1,"task-to-source reference focuses ledger")
    page.locator(".ledger-row.action").first.click()
    verify(page.locator(".task.highlighted").count()==1,"source-to-task reference focuses action")
    # Selection changes invoke actual /api/plan and update focus minutes.
    with page.expect_response(lambda r:r.url.endswith("/api/plan") and r.status==200):
        page.locator("#tasks input[type=checkbox]").first.uncheck()
    page.wait_for_function("document.getElementById('save').textContent.includes('2 actions')")
    verify(page.locator("#budget-legend .budget-key").count()==2,"selection replans across two eligible actions")
    with page.expect_response(lambda r:r.url.endswith("/api/plan") and r.status==200):
        page.select_option("#budget", "30")
    page.wait_for_function("document.getElementById('budget-summary').textContent.includes('/ 30 min')")
    verify(int(page.locator("#metric-minutes").inner_text())<=30,"budget update respected")
    page.locator("#save").click()
    verify(page.locator("#saved-count").inner_text()=="2","explicit approval persists actions")
    page.locator("#focus-list button").first.click()
    verify(page.locator("#timer-toggle").inner_text()=="Pause","confirmed focus timer starts")
    page.locator("#timer-reset").click()
    verify(page.locator("#timer-toggle").inner_text()=="Start","timer reset")
    with page.expect_download() as download_info:
        page.locator("#download").click()
    download=download_info.value
    exported=json.loads(pathlib.Path(download.path()).read_text())
    verify(len(exported["confirmed_ids"])==2 and len(exported["ledger"])>=3,"export contains selected IDs and evidence ledger")
    page.reload(wait_until="networkidle")
    verify(page.locator("#saved-count").inner_text()=="2","confirmed actions survive reload")
    verify(page.locator("#focus-list button").count() == 2,"approved focus plan survives reload")
    page.locator("#saved-list input").first.check()
    page.locator("#clear-completed").click()
    verify(page.locator("#saved-count").inner_text()=="1","completion and clear")
    page.locator("#transcript").fill("I need to submit a report tomorrow. I need to call Riya today. I might go out.")
    page.locator("#analyze").click()
    page.locator("#result").wait_for(state="visible")
    verify("LOCAL RULES" in page.locator("#source-label").inner_text(),"arbitrary typed note local mode")
    verify(page.locator("#tasks article").count()==2,"local note extracted two tasks")
    verify(page.locator(".ledger-row.withheld").count()==1,"local note preserves withheld span")
    page.set_viewport_size({"width":390,"height":844})
    page.evaluate("scrollTo(0,0)")
    page.wait_for_timeout(500)
    verify(page.evaluate('document.documentElement.scrollWidth === innerWidth'),"390px mobile no horizontal overflow")
    page.screenshot(path=str(args.output/"mobile-capture.png"))
    page.locator(".output-panel").scroll_into_view_if_needed()
    page.evaluate("window.scrollTo(0,document.querySelector('.output-panel').getBoundingClientRect().top+scrollY-12)")
    page.wait_for_timeout(400)
    page.screenshot(path=str(args.output/"mobile-review.png"))
    report["viewports"].append({"width":390,"height":844,"screenshot":"mobile-review.png"})
    page.set_viewport_size({"width":320,"height":740})
    verify(page.evaluate('document.documentElement.scrollWidth === innerWidth'),"320px mobile no horizontal overflow")
    page.set_viewport_size({"width":1440,"height":900})
    page.locator('[data-sample="hindi"]').click()
    page.locator("#preview").click()
    page.locator("#result").wait_for(state="visible")
    verify(page.locator(".task-warning").count()==1,"ambiguous Hindi deadline visibly flagged")
    verify(page.locator("#tasks input:checked").count()==1,"ambiguous action not preselected")
    page.evaluate("scrollTo(0,0)")
    page.wait_for_timeout(400)
    page.screenshot(path=str(args.output/"desktop-hindi.png"))
    verify(not report["console_errors"],"no browser console errors or uncaught exceptions")
    browser.close()

report["passed"] = len(report["checks"])
(args.output/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
