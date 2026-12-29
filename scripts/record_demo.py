"""Record the timestamped stdout of demo_live.py as a terminal replay.

This is not a mock UI or screenshots: every displayed event is captured from
the actual subprocess. The final MP4 may compress waiting time to 15 seconds.
Requires Pillow and ffmpeg.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont


def main():
    root=Path(__file__).resolve().parents[1]
    out=root.parent/"vaani-checkpoint-demo.mp4"
    cast=root/"evaluation"/"demo_recording.cast"
    env=os.environ.copy()
    env["PYTHONPATH"]=str(root)
    started=time.monotonic()
    events=[]
    proc=subprocess.Popen([sys.executable,"-u","scripts/demo_live.py"],cwd=root,
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    assert proc.stdout is not None
    for line in proc.stdout:
        events.append((time.monotonic()-started,line.rstrip("\r\n")))
        print(line,end="",flush=True)
    if proc.wait()!=0 or not any("PASS  |" in line for _,line in events):
        raise SystemExit("Live demo did not complete, no video was created.")
    header={"version":2,"width":100,"height":24,"timestamp":int(time.time()),
            "title":"VAANI — actual live terminal demonstration","env":{"TERM":"xterm-256color","SHELL":"bash"}}
    cast.write_text(json.dumps(header)+"\n"+"".join(json.dumps([round(t,3),"o",line+"\r\n"],ensure_ascii=False)+"\n" for t,line in events),encoding="utf-8")
    fps=24; seconds=15; total_frames=fps*seconds
    first=events[0][0]; last=events[-1][0]
    elapsed=max(.1,last-first)
    # Preserve chronology and original lines, compress or expand idle time to
    # keep the required recording at exactly 15 seconds, with a final readable hold.
    mapped=[(min(11.8,max(0,(t-first)*11.8/elapsed)),line) for t,line in events]
    font_path="/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    bold_path="/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    regular=ImageFont.truetype(font_path,22)
    bold=ImageFont.truetype(bold_path,22)
    large=ImageFont.truetype(bold_path,33)
    small=ImageFont.truetype(font_path,16)
    width,height=1920,1080
    ff=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pixel_format","rgb24",
        "-video_size",f"{width}x{height}","-framerate",str(fps),"-i","-",
        "-c:v","libx264","-crf","21","-pix_fmt","yuv420p","-movflags","+faststart",
        "-t","15",str(out)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    assert ff.stdin is not None
    current=[]; index=0; last_count=-1; frame=None
    for frame_no in range(total_frames):
        moment=frame_no/fps
        while index<len(mapped) and mapped[index][0]<=moment:
            current.append(mapped[index][1]);index+=1
        if len(current)!=last_count or frame is None:
            image=Image.new("RGB",(width,height),"#e9ede0");d=ImageDraw.Draw(image)
            d.text((85,50),"VAANI.",font=large,fill="#1f4c3d")
            d.text((85,98),"VOICE TO ACTION  /  SARVAM YEAR-END HACKATHON",font=small,fill="#49665b")
            d.rounded_rectangle((81,153,1839,974),radius=24,fill="#172721")
            d.rounded_rectangle((81,153,1839,213),radius=24,fill="#263e33")
            for i,c in enumerate(("#cf7765","#d5bc77","#92b779")):
                d.ellipse((110+i*29,176,125+i*29,191),fill=c)
            d.text((245,171),"Terminal recording — live API execution",font=small,fill="#dae6d8")
            y=232
            for line in current[-25:]:
                color="#dce9dd";f=regular
                if line.startswith("["):
                    color="#bddf90";f=bold
                elif line.startswith("VAANI") or line.startswith("PASS"):
                    color="#bddf90";f=bold
                elif line.startswith("  >"):
                    color="#eef5e8";f=bold
                elif line.startswith("Synthetic"):
                    color="#b3c3b6"
                d.text((114,y),line,font=f,fill=color)
                y+=27
            d.text((85,1004),"Actual captured stdout  •  synthetic note  •  wait intervals remapped to 15 s; reported latencies are unchanged",font=small,fill="#49665b")
            frame=image.tobytes();last_count=len(current)
        ff.stdin.write(frame)
    ff.stdin.close()
    if ff.wait()!=0:
        raise RuntimeError("Video encoding failed.")
    print("Saved actual recording:",out,flush=True)

if __name__=="__main__":
    main()
