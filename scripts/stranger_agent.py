"""Disclosed simulated first-time user. A goal-directed browser policy, not a human study.

Actions are selected from rendered, accessible control labels and their enabled
state. No app DOM ids, private API calls, or fixture buttons are used to act.
The network observer merely records actual responses triggered by the UI.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

TASK_NOTE = (
    "I need to submit my lab report today. "
    "I need to revise calculus tomorrow. "
    "I might watch a movie."
)
PERSONAS = {
    "voice-first": {
        "goal": "Turn my own mixed-priority note into a 30-minute plan and start a block. Prefer voice; use text if voice is unavailable.",
        "viewport": {"width": 1280, "height": 900},
        "prefer_voice": True,
    },
    "mobile-typed": {
        "goal": "On a phone-sized viewport, type my own note, review the plan and start a block.",
        "viewport": {"width": 390, "height": 844},
        "prefer_voice": False,
    },
}


class UsabilityAgent:
    def __init__(self, page, output: Path, persona: str, version: str):
        self.page = page
        self.output = output
        self.persona = PERSONAS[persona]
        self.start = time.perf_counter()
        self.report = {
            "participant_type": "SIMULATED_BROWSER_AGENT_NOT_HUMAN",
            "policy": "visible semantic control selection with deterministic recovery; no human participant",
            "persona": persona,
            "goal": self.persona["goal"],
            "version": version,
            "note": TASK_NOTE,
            "viewport": self.persona["viewport"],
            "events": [],
            "frictions": [],
            "checks": {},
            "network": [],
            "console_errors": [],
        }
        page.on("pageerror", lambda error: self.report["console_errors"].append(str(error)))
        page.on("console", lambda message: self.report["console_errors"].append(message.text)
                if message.type == "error" else None)
        page.on("response", self.observe_response)

    def observe_response(self, response):
        if "/api/" in response.url:
            self.report["network"].append({"endpoint": "/" + response.url.split("/api/")[-1], "status": response.status})

    def event(self, kind: str, action: str, detail: str = ""):
        self.report["events"].append({
            "at_s": round(time.perf_counter() - self.start, 3),
            "kind": kind,
            "action": action,
            "detail": detail,
        })

    def screenshot(self, name):
        self.page.screenshot(path=str(self.output / f"{name}.png"))

    def button(self, label):
        # Resolve via accessible display names, as a screen-reader-like agent.
        return self.page.get_by_role("button", name=re.compile(label, re.I)).first

    def visible(self, locator):
        return locator.count() > 0 and locator.is_visible()

    def move_click(self, locator, label):
        if not self.visible(locator) or not locator.is_enabled():
            raise RuntimeError(f"Control unavailable: {label}")
        locator.scroll_into_view_if_needed()
        # Real pointer click, with a diagnostic cursor marker in the recording.
        box = locator.bounding_box()
        if box:
            x, y = box["x"] + box["width"]/2, box["y"] + box["height"]/2
            self.page.mouse.move(x, y, steps=8)
            self.page.evaluate("""({x,y}) => {
                let m=document.getElementById('audit-cursor');
                if(!m){m=document.createElement('div');m.id='audit-cursor';
                    m.setAttribute('aria-hidden','true');
                    Object.assign(m.style,{position:'fixed',zIndex:'2147483647',
                        width:'20px',height:'20px',border:'2px solid #a65134',
                        borderRadius:'50%',background:'#f1b69a55',
                        pointerEvents:'none',transform:'translate(-50%,-50%)'});
                    document.body.append(m);}
                m.style.left=x+'px';m.style.top=y+'px';
            }""", {"x": x, "y": y})
        self.event("click", label)
        self.page.wait_for_timeout(280)
        locator.click()
        self.page.wait_for_timeout(600)

    def status(self):
        status = self.page.get_by_role("status").first
        return status.inner_text().strip() if self.visible(status) else ""

    def run(self, url):
        p = self.page
        p.goto(url, wait_until="networkidle")
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(800)
        self.event("observe", "Workspace loaded", p.title())
        self.screenshot("01-open")
        if self.persona["prefer_voice"]:
            voice = self.button(r"start voice recording|record a note")
            if self.visible(voice) and voice.is_enabled():
                self.event("decide", "Try voice capture", "Voice is presented as an available enabled button.")
                self.move_click(voice, "Record a note")
                message = self.status()
                if re.search(r"api key|unavailable|configure|live.*required", message, re.I):
                    self.report["frictions"].append({
                        "type": "enabled_but_unavailable",
                        "control": "Record a note",
                        "observed": message,
                        "at_s": round(time.perf_counter() - self.start, 3),
                    })
                    self.event("blocked", "Voice unavailable after click", message)
                    self.screenshot("02-voice-blocked")
                    p.wait_for_timeout(1200)
                else:
                    self.event("observe", "Voice control response", message)
            else:
                self.event("observe", "Voice not actionable", "Record control is absent or disabled; choose the text route.")
                self.screenshot("02-voice-state")
                p.wait_for_timeout(700)

        text = p.get_by_role("textbox", name=re.compile(r"transcript|note|type", re.I)).first
        self.move_click(text, "Editable note")
        text.fill(TASK_NOTE)
        self.event("type", "Enter original example-free note", TASK_NOTE)
        p.wait_for_timeout(500)
        budget = p.get_by_role("combobox", name=re.compile("focus budget|time budget", re.I)).first
        budget.select_option("30")
        self.event("select", "30-minute focus budget")
        action = self.button(r"build.*(?:draft|plan)")
        self.move_click(action, "Build plan")
        p.get_by_role("heading", name=re.compile("review your actions", re.I)).wait_for()
        # A confirmed-action CTA exists only when a real draft is rendered.
        confirm = self.button(r"confirm.*actions?")
        confirm.wait_for(state="visible", timeout=15000)
        p.wait_for_timeout(750)
        self.event("observe", "Review draft and source", confirm.inner_text())
        self.screenshot("03-review")
        self.report["checks"]["draft_visible"] = True
        self.report["checks"]["local_provenance_visible"] = p.get_by_text("LOCAL RULES · NO API", exact=True).is_visible()

        # Review the task selection via accessible checkbox titles; user-confirmed
        # tasks are already selected by the product, so no invented changes.
        selected = []
        for cb in p.get_by_role("checkbox").all():
            if cb.is_visible() and cb.is_checked():
                selected.append(cb.get_attribute("aria-label") or "")
        self.event("observe", "Review preselected actions", "; ".join(selected))
        self.report["selected_count"] = len(selected)
        self.move_click(confirm, "Confirm actions")
        self.screenshot("04-confirmed")
        self.event("observe", "Confirmation result", self.status())
        self.report["checks"]["confirmation_visible"] = "confirmed" in self.status().lower()
        # Focus controls have the accessible button name Start. Prefer an enabled
        # block, not the disabled timer button. If none, report failure.
        starts = p.get_by_role("button", name="Start", exact=True).all()
        start = next((b for b in starts if self.visible(b) and b.is_enabled()), None)
        if start is None:
            self.report["frictions"].append({"type": "no_actionable_start", "observed": "No enabled Start control after confirmation"})
            raise RuntimeError("No startable block.")
        self.move_click(start, "Start a focus block")
        p.wait_for_timeout(800)
        self.screenshot("05-timer")
        pause = self.button(r"^pause$")
        self.report["checks"]["timer_started"] = self.visible(pause) and pause.is_enabled()
        self.event("observe", "Focus session started", "Timer has enabled Pause." if self.report["checks"]["timer_started"] else "No Pause control.")
        self.report["checks"]["no_horizontal_overflow"] = p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        p.wait_for_timeout(800)

    def finalize(self):
        self.report["elapsed_wall_s"] = round(time.perf_counter() - self.start, 3)
        self.report["clicks"] = sum(e["kind"] == "click" for e in self.report["events"])
        self.report["blocked_interactions"] = len(self.report["frictions"])
        self.report["goal_completed"] = all(self.report["checks"].get(k, False) for k in (
            "draft_visible", "local_provenance_visible", "confirmation_visible", "timer_started"
        ))
        self.report["checks"]["console_clean"] = not self.report["console_errors"]
        (self.output / "agent-report.json").write_text(json.dumps(self.report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8765")
    ap.add_argument("--executable")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", required=True)
    ap.add_argument("--persona", choices=PERSONAS, default="voice-first")
    ap.add_argument("--no-video", action="store_true")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    options = {}
    if not args.no_video:
        options.update(record_video_dir=str(args.output / "raw"), record_video_size=PERSONAS[args.persona]["viewport"])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.executable, headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--single-process"])
        context = browser.new_context(viewport=PERSONAS[args.persona]["viewport"], device_scale_factor=1, **options)
        page = context.new_page()
        agent = UsabilityAgent(page, args.output, args.persona, args.version)
        try:
            agent.run(args.url)
        except Exception as exc:
            agent.event("error", "Workflow stopped", str(exc))
            agent.report["error"] = str(exc)
            try:
                agent.screenshot("error")
            except Exception:
                pass
        finally:
            agent.finalize()
            video = page.video
            context.close()
            if video:
                video.save_as(str(args.output / "agent-session.webm"))
            browser.close()
    print(json.dumps({k: agent.report.get(k) for k in ("participant_type","version","persona","goal_completed","blocked_interactions","clicks","checks","frictions","error")}, ensure_ascii=False, indent=2))
    return 0 if agent.report["goal_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
