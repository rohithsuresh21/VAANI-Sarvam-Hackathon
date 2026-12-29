"""Live provider browser workflow. Uploads a disclosed synthetic speech fixture.
The recording is of real UI interactions, not a microphone test or a human speech benchmark.
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8766")
p.add_argument("--executable")
p.add_argument("--audio",type=Path,required=True)
p.add_argument("--output",type=Path,required=True)
args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
report={"synthetic_audio":True,"checks":[],"errors":[]}

def check(condition,label):
    assert condition,label
    report["checks"].append(label)

with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=args.executable,headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--single-process"])
    context=browser.new_context(viewport={"width":1440,"height":1000},device_scale_factor=1,
        record_video_dir=str(args.output/"video"),record_video_size={"width":1440,"height":1000})
    page=context.new_page()
    page.on("pageerror",lambda e: report["errors"].append(str(e)))
    page.on("console",lambda e: report["errors"].append(e.text) if e.type=="error" else None)
    page.goto(args.url,wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    check("Live API configured" in page.locator("#connection").inner_text(),"live server key configured")
    page.wait_for_timeout(1800)
    with page.expect_response(lambda r:r.url.endswith("/api/transcribe"),timeout=60000) as speech:
        page.locator("#upload").set_input_files(str(args.audio))
    transcribe=speech.value
    check(transcribe.status==200,"Saaras audio upload HTTP success")
    stt=transcribe.json()
    report["transcription"]=stt
    page.wait_for_function("document.getElementById('transcript').value.length>3")
    page.wait_for_timeout(1800)
    # Preserve exact transcript in audit; user edits are possible, never silently correct ASR.
    check(page.locator("#transcript").input_value()==stt["transcript"],"real editable ASR transcript displayed")
    with page.expect_response(lambda r:r.url.endswith("/api/analyze"),timeout=100000) as extraction:
        page.locator("#analyze").click()
    analyze=extraction.value
    check(analyze.status==200,"live structured task analysis HTTP success")
    draft=analyze.json()
    report["analysis"]=draft
    page.locator("#result").wait_for(state="visible")
    check(len(draft["tasks"])>0,"live pipeline returned at least one draft task")
    check(all(draft["transcript"][t["span"]["start"]:t["span"]["end"]]==t["evidence"] for t in draft["tasks"]),"all returned evidence exact offsets")
    page.wait_for_timeout(1400)
    page.screenshot(path=str(args.output/"live-review.png"),full_page=True)
    page.locator(".task-evidence button").first.click()
    page.wait_for_timeout(1000)
    page.locator(".ledger-row.action").first.click()
    page.wait_for_timeout(1400)
    with page.expect_response(lambda r:r.url.endswith("/api/speak"),timeout=60000) as playback:
        page.locator("#speak").click()
    tts=playback.value
    check(tts.status==200,"Bulbul read-back generated")
    speech_result=tts.json()
    report["readback_trace"]=speech_result["trace"]
    page.locator("#player").wait_for(state="visible")
    check(page.locator("#player").get_attribute("src").startswith("data:audio/wav;base64,"),"browser player contains provider WAV")
    page.wait_for_timeout(2200)
    if not page.locator("#save").is_disabled():
        page.locator("#save").click()
        page.wait_for_timeout(1000)
        check(int(page.locator("#saved-count").inner_text())>0,"explicit review approval stored on device")
    page.locator("#trace").scroll_into_view_if_needed()
    page.wait_for_timeout(2200)
    check(page.locator(".trace-row").count()>=3,"all three provider stages visible in request trace")
    page.screenshot(path=str(args.output/"live-trace.png"))
    page.wait_for_timeout(1000)
    video=page.video
    context.close()
    video.save_as(str(args.output/"browser-demo.webm"))
    browser.close()
report["passed"]=len(report["checks"])
(args.output/"live-browser-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k not in ("transcription","analysis","readback_trace")},indent=2))
