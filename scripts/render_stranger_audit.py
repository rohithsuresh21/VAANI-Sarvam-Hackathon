"""Render a labeled supplemental audit from recorded browser sessions."""
import argparse
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H = 1920, 1080
PAPER, FOREST, INK, MUTED, LINE = "#f4f0e7", "#28472e", "#222c23", "#6c7367", "#c9c9b9"
WHITE, OCHRE = "#fffcf4", "#ad573a"


def font(n, serif=False):
    f = ImageFont.truetype(str(ROOT / "app/static/fonts" / ("newsreader.woff2" if serif else "manrope.woff2")), n)
    f.set_variation_by_axes([400 if serif else 450])
    return f


def canvas(bg=PAPER):
    im = Image.new("RGB", (W, H), bg)
    return im, ImageDraw.Draw(im)


def label(d, xy, s, size=24, fill=INK, serif=False):
    d.text(xy, s, font=font(size, serif), fill=fill)


def lines(d, xy, values, size=30, fill=INK, spacing=1.35, serif=False):
    x, y = xy
    for s in values:
        label(d, (x, y), s, size, fill, serif)
        y += int(size * spacing)
    return y


def header(d, section, dark=False):
    fg = WHITE if dark else FOREST
    label(d, (56, 24), "vaani.", 38, fg, True)
    label(d, (224, 32), section, 22, fg)
    label(d, (1092, 32), "AUTOMATED BROWSER AGENT  /  NO HUMAN PARTICIPANT", 22, fg)
    d.line((56, 80, 1864, 80), fill="#90a092" if dark else LINE, width=2)


def footer(d, s, dark=False):
    d.line((56, 1009, 1864, 1009), fill="#90a092" if dark else LINE, width=2)
    label(d, (56, 1025), s, 22, WHITE if dark else MUTED)


def make_cards(evidence, out):
    out.mkdir(exist_ok=True, parents=True)
    reports = {name: json.loads((evidence / name / "agent-report.json").read_text()) for name in ("baseline", "fixed", "mobile")}
    def clicks(name):
        return sum(e["kind"] == "click" for e in reports[name]["events"])
    def blocked(name):
        return sum(e["kind"] == "blocked" for e in reports[name]["events"])
    im, d = canvas(FOREST)
    header(d, "CHECKPOINT 3  /  SUPPLEMENTAL AUDIT", True)
    label(d, (100, 164), "FIRST-USE AUDIT", 25, "#b9c8ae")
    lines(d, (94, 249), ["Make the next", "move obvious."], 156, WHITE, 0.88, True)
    d.line((100, 620, 1820, 620), fill="#90a092", width=2)
    lines(d, (100, 670), ["One first-use goal. Same automated policy.", "A real browser recording, before and after one fix."], 40, WHITE)
    label(d, (100, 931), "This is a simulated usability audit, not a recorded stranger test.", 28, "#d5dfc8")
    footer(d, "VAANI  /  Voice to action  /  December 2026", True)
    im.save(out / "intro.png")
    for name, stage, kicker, title, body, metric_color in [
        ("baseline", "01 / BEFORE", "BASELINE V2", ["Voice looks", "available."], ["The agent attempts", "voice capture, hits", "an API-key error,", "then recovers using text."], OCHRE),
        ("fixed", "03 / AFTER", "CHECKPOINT 3 FIX", ["The next move", "is visible."], ["The same policy skips", "unavailable voice", "capture, types a note,", "and starts a focus block."], FOREST),
    ]:
        im, d = canvas()
        header(d, stage)
        d.rectangle((46, 90, 1330, 994), fill=WHITE, outline=LINE, width=2)
        label(d, (1372, 127), kicker, 24, MUTED)
        lines(d, (1370, 183), title, 55, INK, 1.03, True)
        lines(d, (1372, 337), body, 29, MUTED, 1.40)
        d.line((1372, 537, 1864, 537), fill=LINE, width=2)
        label(d, (1372, 577), str(clicks(name)), 120, FOREST, True)
        label(d, (1500, 630), "clicks", 32)
        label(d, (1372, 745), str(blocked(name)), 120, metric_color, True)
        label(d, (1500, 785), "blocked", 32)
        label(d, (1500, 826), "interactions", 32)
        label(d, (1372, 934), "Goal finished in this run.", 24, FOREST)
        footer(d, "Actual browser recording  /  1280 × 900  /  Local mode  /  Results are not human timings")
        im.save(out / (name + ".png"))
    im, d = canvas()
    header(d, "02 / THE FIX")
    label(d, (56, 122), "Show capability before the click.", 74, INK, True)
    label(d, (56, 221), "One targeted change to the capture controls and the alternative path.", 30, MUTED)
    for x, name, tag, desc, col in [(56, "baseline", "BEFORE", "Enabled control; error after click.", OCHRE), (980, "fixed", "AFTER", "Disabled control; typed path explained.", FOREST)]:
        label(d, (x, 302), tag, 25, col)
        label(d, (x, 347), desc, 29, INK)
        file = "02-voice-blocked.png" if name == "baseline" else "02-voice-state.png"
        src = Image.open(evidence / name / file).convert("RGB").crop((48, 230, 547, 740))
        src.thumbnail((860, 525), Image.Resampling.LANCZOS)
        # Enlarged without stretching; preserve the actual screenshot.
        src = src.resize((510, 521), Image.Resampling.LANCZOS)
        im.paste(src, (x, 399))
        d.rectangle((x-1, 398, x+511, 921), outline=LINE, width=2)
        if name == "baseline":
            label(d, (x+535, 590), "API key", 34, col)
            label(d, (x+535, 631), "required", 34, col)
        else:
            label(d, (x+535, 477), "Local mode", 34, col)
            label(d, (x+535, 518), "guidance", 34, col)
    footer(d, "Actual screenshots from both browser runs; no synthetic interface.")
    im.save(out / "change.png")
    im, d = canvas()
    header(d, "04 / MOBILE VERIFICATION")
    d.rounded_rectangle((112, 106, 544, 994), radius=26, fill=INK)
    label(d, (630, 197), "Same task, small screen.", 76, INK, True)
    lines(d, (632, 307), ["390 × 844 viewport. The mobile-typed agent", "builds the plan, confirms actions and starts a timer."], 33, MUTED)
    d.line((632, 440, 1864, 440), fill=LINE, width=2)
    label(d, (632, 506), str(clicks("mobile")), 128, FOREST, True)
    label(d, (766, 568), "clicks", 39)
    label(d, (1082, 506), str(blocked("mobile")), 128, FOREST, True)
    label(d, (1214, 568), "blocked interactions", 39)
    label(d, (632, 727), "Goal completed", 49, FOREST, True)
    label(d, (632, 817), "Independent fresh browser context.", 29, MUTED)
    footer(d, "Actual mobile browser recording excerpt  /  Local mode")
    im.save(out / "mobile.png")
    im, d = canvas(FOREST)
    header(d, "05 / RESULT", True)
    label(d, (94, 150), "One less dead end.", 110, WHITE, True)
    d.line((100, 310, 1820, 310), fill="#90a092", width=2)
    for x, val, cap in [(100, f"{clicks('baseline')} to {clicks('fixed')}", "Clicks on the same task"), (734, f"{blocked('baseline')} to {blocked('fixed')}", "Blocked interactions"), (1366, f"{sum(bool(r.get('goal_completed')) for r in reports.values())} / {len(reports)}", "Agent runs completed")]:
        label(d, (x, 381), val, 103, WHITE, True)
        label(d, (x, 531), cap, 27, "#d5dfc8")
    d.line((100, 635, 1820, 635), fill="#90a092", width=2)
    lines(d, (100, 695), ["All automated runs reached an active focus timer.", "A consenting first-time human is still required for the official checkpoint."], 38, WHITE)
    footer(d, "Supplemental evidence  /  Scripted action counts, not a statistically representative human study", True)
    im.save(out / "result.png")


def run(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def render(evidence, out, sound, destination):
    make_cards(evidence, out)
    fade = "fade=t=in:st=0:d=0.14:color=0x28472e"
    opts = ["-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-threads","4","-r","30","-an"]
    segments = []
    def still(name, duration):
        target = out / f"{len(segments):02d}-{name}.mp4"
        run("-loop","1","-framerate","30","-i",out / (name+".png"),"-vf",fade,"-t",duration,*opts,target)
        segments.append(target)
    def recording(name,duration,x,y,w,h,seek=0):
        target = out / f"{len(segments):02d}-{name}.mp4"
        run("-ss",seek,"-i", evidence/name/"agent-session.webm","-loop","1","-framerate","30","-i",out/(name+".png"),
            "-filter_complex_threads","2","-filter_complex",f"[0:v]fps=30,scale={w}:{h}[v];[1:v][v]overlay={x}:{y}:shortest=1,{fade}[s]",
            "-map","[s]","-t",duration,*opts,target)
        segments.append(target)
    still("intro", 3.4)
    recording("baseline", 12.6,48,92,1280,900)
    still("change",5.0)
    recording("fixed", 10.96,48,92,1280,900)
    recording("mobile",6.1,133,128,390,844,4)
    still("result",5.0)
    listing=out/"concat.txt"
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in segments))
    run("-f","concat","-safe","0","-i",listing,"-c","copy",out/"silent.mp4")
    # Original generated soundtrack sampled as transition cues; quiet underneath evidence.
    run("-i",out/"silent.mp4","-i",sound,"-filter_complex",
        "[1:a]atrim=0:7.6,asetpts=PTS-STARTPTS,volume=0.22,afade=t=in:st=0:d=0.35,afade=t=out:st=6.7:d=0.9,asplit=3[a][b][c];[b]adelay=15500:all=1[b2];[c]adelay=35600:all=1[c2];[a][b2][c2]amix=inputs=3:normalize=0,apad[m]",
        "-map","0:v","-map","[m]","-c:v","copy","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",destination)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--sound",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    render(a.evidence.resolve(), a.work.resolve(), a.sound.resolve(), a.output.resolve())
