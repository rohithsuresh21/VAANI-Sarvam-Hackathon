from __future__ import annotations

import asyncio
import hashlib
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .engine import InvalidExtraction, decode, fallback_payload, merge_rules, payload, verify, verify_model
from .fixtures import SAMPLES, sample
from .coalesce import SingleFlight
from .planner import plan
from .sarvam import Sarvam, UpstreamFailure

load_dotenv()
STATIC = Path(__file__).parent / "static"

LANGUAGES = {"en-IN", "hi-IN", "ta-IN", "te-IN", "bn-IN", "mr-IN", "gu-IN", "kn-IN", "ml-IN", "pa-IN", "od-IN"}
MAX_AUDIO = 8 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=httpx.Timeout(40, connect=5), limits=httpx.Limits(max_connections=12, max_keepalive_connections=6)) as client:
        app.state.sarvam = Sarvam(client)
        app.state.gate = asyncio.Semaphore(4)
        app.state.flight = SingleFlight()
        yield


app = FastAPI(title="VAANI", version="0.3.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        length = request.headers.get("content-length")
        try:
            if length and int(length) > MAX_AUDIO + 128 * 1024:
                return JSONResponse({"detail": "Request is too large."}, status_code=413)
        except ValueError:
            return JSONResponse({"detail": "Invalid request length."}, status_code=400)
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
                # Behind a trusted reverse proxy, normalize forwarded host/scheme or use same-origin.
                return JSONResponse({"detail": "Cross-origin requests are not allowed."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob: data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(UpstreamFailure)
async def failure(_: Request, exc: UpstreamFailure):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.exception_handler(InvalidExtraction)
async def invalid(_: Request, exc: InvalidExtraction):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


class AnalyzeRequest(BaseModel):
    transcript: str = Field(min_length=2, max_length=3600)
    language: str = "en-IN"
    budget_minutes: int = Field(default=60, ge=10, le=180, strict=True)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=350)
    language: str = "en-IN"


class SampleRequest(BaseModel):
    key: Literal["english", "tamil", "hindi"] = "english"
    budget_minutes: int = Field(default=60, ge=10, le=180, strict=True)


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def validate_language(language: str):
    if language not in LANGUAGES:
        raise HTTPException(422, "Unsupported playback language. Select a supported language.")


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/status")
async def status():
    return {"live_configured": bool(app.state.sarvam.key),
            "models": [Sarvam.ASR, Sarvam.CHAT, Sarvam.TTS]}


@app.get("/api/samples")
async def samples():
    return {k: {"transcript": v["transcript"], "language": v["language"]} for k, v in SAMPLES.items()}


@app.post("/api/sample")
async def demo(data: SampleRequest):
    transcript, language, extraction = sample(data.key)
    result = verify(transcript, extraction, today(), data.budget_minutes)
    for task in result["tasks"]:
        task["origin"] = "fixture"
    result["attribution"] = {"sarvam_tasks": 0, "rule_tasks": 0}
    return {**result,
            "source": "fixture", "transcript": transcript, "language": language, "trace": []}


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...)):
    if not file.content_type or not (file.content_type.startswith(("audio/", "video/")) or file.content_type == "application/octet-stream"):
        raise HTTPException(415, "Upload a supported audio recording.")
    audio = await file.read(MAX_AUDIO + 1)
    await file.close()
    if not audio:
        raise HTTPException(422, "The audio clip is empty.")
    if len(audio) > MAX_AUDIO:
        raise HTTPException(413, "Audio exceeds the 8 MB limit.")
    async with bounded_gate():
        result, trace = await app.state.sarvam.transcribe(audio, file.filename or "note.webm", file.content_type)
    return {**result, "trace": trace, "source": "live"}


@asynccontextmanager
async def bounded_gate():
    try:
        await asyncio.wait_for(app.state.gate.acquire(), timeout=8)
    except TimeoutError:
        raise HTTPException(503, "VAANI is busy. Please retry shortly.")
    try:
        yield
    finally:
        app.state.gate.release()


class PlanTask(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=110)
    duration_minutes: int = Field(ge=5, le=180, strict=True)
    priority_score: int = Field(ge=-100, le=100, strict=True)
    first_step: str = Field(min_length=1, max_length=180)
    clarification: str | None = Field(default=None, max_length=250)


class PlanRequest(BaseModel):
    tasks: list[PlanTask] = Field(max_length=16)
    budget_minutes: int = Field(ge=10, le=180, strict=True)


@app.post("/api/plan")
async def replan(data: PlanRequest):
    if len({t.id for t in data.tasks}) != len(data.tasks):
        raise HTTPException(422, "Duplicate task IDs.")
    tasks = sorted((t.model_dump() for t in data.tasks), key=lambda t: -t["priority_score"])
    focus, used = plan(tasks, data.budget_minutes)
    return {"focus": focus, "proposed_minutes": used, "budget_minutes": data.budget_minutes}


@app.post("/api/preview")
async def preview(data: AnalyzeRequest):
    validate_language(data.language)
    transcript = data.transcript.strip()
    if len(transcript) < 2:
        raise HTTPException(422, "Enter or record a note first.")
    result = merge_rules(transcript, None, today(), data.budget_minutes, data.language)
    return {**result, "source": "local", "language": data.language, "trace": [], "transcript": transcript,
            "warning": "Local commitment rules only. No Sarvam request was made; coverage is limited."}


@app.post("/api/analyze")
async def analyze(data: AnalyzeRequest):
    validate_language(data.language)
    transcript = data.transcript.strip()
    if len(transcript) < 2:
        raise HTTPException(422, "Enter or record a note first.")
    request_date = today()
    key = hashlib.sha256(json.dumps([transcript, data.language, data.budget_minutes, request_date.isoformat()], ensure_ascii=False).encode()).hexdigest()
    try:
        result, shared = await app.state.flight.run(key, lambda: _analyze(transcript, data, request_date))
        return {**result, "coalesced": shared}
    except OverflowError:
        raise HTTPException(503, "VAANI is busy. Please retry shortly.")


async def _analyze(transcript: str, data: AnalyzeRequest, request_date):
    traces = []
    result = None
    warning = None
    async with bounded_gate():
        try:
            raw, trace = await app.state.sarvam.extract(payload(transcript, data.language))
            traces.append(trace)
            try:
                result = verify_model(transcript, raw, request_date, data.budget_minutes)
            except InvalidExtraction:
                result = None
            if result is None or (result["verification"]["candidates"] > 0 and not result["tasks"] and any("Source withheld" not in r["reason"] for r in result["rejected"])):
                raw, trace = await app.state.sarvam.extract(fallback_payload(transcript, data.language), strategy="quote")
                traces.append(trace)
                result = verify(transcript, decode(raw), request_date, data.budget_minutes)
        except (InvalidExtraction, UpstreamFailure) as exc:
            if isinstance(exc, UpstreamFailure) and exc.status in (503, 429):
                raise
            warning = "Sarvam task enrichment failed verification. Any recovered actions below are explicitly rule-based."
    result = merge_rules(transcript, result, request_date, data.budget_minutes, data.language)
    labels = result["attribution"]
    if labels["rule_tasks"]:
        warning = warning or "Explicit commitment rules recovered spans that the model did not extract. These are review-only starter suggestions."
    if not traces and not result["tasks"]:
        raise UpstreamFailure("Sarvam could not generate a task draft. Try another note or retry.")
    source = "hybrid" if labels["sarvam_tasks"] and labels["rule_tasks"] else "rules" if labels["rule_tasks"] else "live"
    return {**result, "source": source, "language": data.language, "trace": traces,
            "transcript": transcript, "warning": warning}


@app.post("/api/speak")
async def speak(data: SpeechRequest):
    validate_language(data.language)
    async with bounded_gate():
        audio, trace = await app.state.sarvam.speak(data.text, data.language)
    return {"audio": audio, "trace": trace, "source": "live"}
