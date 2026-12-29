from __future__ import annotations

import os
import time
from dataclasses import dataclass


import httpx


@dataclass
class UpstreamFailure(Exception):
    message: str
    status: int = 502

    def __str__(self):
        return self.message


def extraction_schema(strategy: str = "span") -> dict:
    # Keep the provider schema simple; local Pydantic validation enforces bounds.
    props = {
        "title": {"type": "string", "minLength": 2, "maxLength": 110}, "segment_id": {"type": "integer", "minimum": 0},
        "deadline_quote": {"type": "string", "maxLength": 100},
        "urgency": {"type": "string", "enum": ["high", "normal", "low"]},
        "minutes": {"type": "integer", "minimum": 5, "maximum": 180}, "first_step": {"type": "string", "minLength": 2, "maxLength": 180},
        "needs_clarification": {"type": "boolean"}, "question": {"type": "string", "maxLength": 160}
    }
    if strategy == "quote":
        props.pop("segment_id")
        props["evidence"] = {"type": "string", "minLength": 2, "maxLength": 600}
    return {"type": "object", "properties": {
        "tasks": {"type": "array", "maxItems": 8, "items": {"type": "object", "properties": props,
                 "required": list(props), "additionalProperties": False}},
        "reply": {"type": "string", "minLength": 1, "maxLength": 350}},
        "required": ["tasks", "reply"], "additionalProperties": False}


class Sarvam:
    ASR = "saaras:v4"
    CHAT = "sarvam-105b"
    TTS = "bulbul:v4-flash"

    def __init__(self, client: httpx.AsyncClient, key: str | None = None):
        self.client = client
        self.key = key if key is not None else os.getenv("SARVAM_API_KEY", "")

    async def _request(self, path: str, **kwargs) -> tuple[dict, dict]:
        if not self.key:
            raise UpstreamFailure("Set SARVAM_API_KEY in the server .env before using Live mode.", 503)
        started = time.perf_counter()
        try:
            response = await self.client.post(
                "https://api.sarvam.ai" + path,
                headers={"api-subscription-key": self.key}, **kwargs
            )
        except httpx.TimeoutException as exc:
            raise UpstreamFailure("Sarvam timed out. Please try again.", 504) from exc
        except httpx.RequestError as exc:
            raise UpstreamFailure("Could not reach Sarvam. Check network connectivity.") from exc
        if response.status_code in (401, 403):
            raise UpstreamFailure("Sarvam rejected the configured API key. Check Indus.", 503)
        if response.status_code == 402:
            raise UpstreamFailure("Sarvam credits are exhausted.", 503)
        if response.status_code == 429:
            raise UpstreamFailure("Sarvam rate limit reached. Wait briefly before retrying.", 429)
        if not response.is_success:
            raise UpstreamFailure(f"Sarvam returned HTTP {response.status_code}. Check request/model settings.")
        try:
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError()
        except ValueError as exc:
            raise UpstreamFailure("Sarvam returned an unreadable response.") from exc
        trace = {"latency_ms": round((time.perf_counter() - started) * 1000),
                 "request_id": body.get("request_id") or body.get("id") or response.headers.get("x-request-id"),
                 "provider": "Sarvam", "source": "live"}
        return body, trace

    async def transcribe(self, audio: bytes, filename: str, content_type: str) -> tuple[dict, dict]:
        body, trace = await self._request("/speech-to-text",
            files={"file": (filename, audio, content_type)},
            data={"model": self.ASR, "mode": "codemix", "language_code": "unknown"})
        transcript = body.get("transcript")
        if not isinstance(transcript, str) or not transcript.strip():
            raise UpstreamFailure("The recording produced no usable transcript.", 422)
        trace.update({"model": self.ASR, "stage": "speech-to-text"})
        return {"transcript": transcript.strip(), "language": body.get("language_code"),
                "language_probability": body.get("language_probability")}, trace

    async def extract(self, messages: list[dict], strategy: str = "span") -> tuple[str, dict]:
        body, trace = await self._request("/v2/chat/completions", json={
            "model": self.CHAT, "messages": messages,
            "temperature": 0.15, "reasoning_effort": None,
            "max_tokens": 4096, "response_format": {"type": "json_schema", "json_schema": {
                "name": "task_draft", "strict": True, "schema": extraction_schema(strategy)}},
        })
        try:
            choice = body["choices"][0]
            content = choice["message"]["content"]
            if choice.get("finish_reason") == "length" or not isinstance(content, str) or not content.strip():
                raise ValueError()
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise UpstreamFailure("Sarvam did not return a complete task draft. Shorten your note or retry.") from exc
        trace.update({"model": self.CHAT, "stage": "task extraction", "usage": body.get("usage"), "strategy": strategy})
        return content, trace

    async def speak(self, text: str, language: str) -> tuple[str, dict]:
        body, trace = await self._request("/text-to-speech", json={
            "model": self.TTS, "text": text, "language_code": language
        })
        audios = body.get("audios")
        if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
            raise UpstreamFailure("Sarvam did not return playable audio.")
        trace.update({"model": self.TTS, "stage": "text-to-speech"})
        return audios[0], trace
