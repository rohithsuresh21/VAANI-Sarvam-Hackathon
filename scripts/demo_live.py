"""Run the same server routes with live Sarvam calls and a synthetic audio note."""
from __future__ import annotations
import base64
import warnings
from pathlib import Path
import json
import sys

warnings.filterwarnings("ignore", category=DeprecationWarning)
from fastapi.testclient import TestClient
from app.main import app

def call(client, path, **kwargs):
    response = client.post(path, **kwargs)
    response.raise_for_status()
    result = response.json()
    if "trace" in result:
        trace = result["trace"]
        for item in trace if isinstance(trace, list) else [trace]:
            print(f"  {item['model']}  |  {item['latency_ms']} ms  |  request {str(item.get('request_id') or 'n/a')[:17]}", flush=True)
    return result

def main():
    test_note = "I need to finish my assignment today. Submit lab report tomorrow."
    print("VAANI  /  LIVE INTEGRATION DEMO", flush=True)
    print("Synthetic test note — not a recording of a real person.", flush=True)
    print(f"INPUT: {test_note}", flush=True)
    with TestClient(app) as client:
        print("\n[1] Generate test audio with Bulbul", flush=True)
        speech = call(client,"/api/speak", json={"text": test_note,"language":"en-IN"})
        audio = base64.b64decode(speech["audio"], validate=True)
        print(f"  WAV audio received: {len(audio):,} bytes", flush=True)
        print("\n[2] Transcribe the audio with Saaras", flush=True)
        trans = call(client, "/api/transcribe", files={"file": ("synthetic-note.wav", audio, "audio/wav")})
        print(f"  Transcript: {trans['transcript']}", flush=True)
        print("\n[3] Extract and verify an action plan", flush=True)
        plan = call(client,"/api/analyze",json={"transcript":trans["transcript"],"language":"en-IN","budget_minutes":60})
        print(f"  Source: {plan['source']}  |  {len(plan['tasks'])} grounded tasks",flush=True)
        for task in plan["tasks"]:
            print(f"  > {task['title']}  ({task['origin']})",flush=True)
            print(f"    Evidence: {task['evidence']}  |  due: {task['due_date'] or 'review'}",flush=True)
        if not plan["tasks"]:
            raise RuntimeError("No grounded task was returned; demo not successful.")
        print(f"  Focus plan: {plan['proposed_minutes']} / 60 minutes", flush=True)
        print("\nPASS  |  Real speech, transcript and reviewable action draft.", flush=True)
        print("No API keys in source or video; confirmation remains with the user.",flush=True)
        Path("evaluation/demo_trace.json").write_text(json.dumps({
            "input": test_note, "synthetic_audio": True, "tts":speech["trace"],
            "transcript":trans,"analysis":plan},ensure_ascii=False,indent=2),encoding="utf-8")

if __name__ == "__main__":
    main()
