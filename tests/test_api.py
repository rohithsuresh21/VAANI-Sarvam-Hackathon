import json
import unittest
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.sarvam import Sarvam
from app.fixtures import sample
from app.engine import segments


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client.__enter__()
        self.requests = []

        def handler(req):
            self.requests.append(req)
            if req.url.path == "/v2/chat/completions":
                note, _, extraction = sample("english")
                mock = extraction.model_dump()
                for task in mock["tasks"]:
                    task["segment_id"] = next(i for i, span in enumerate(segments(note)) if task["evidence"] in span)
                    task.pop("evidence")
                    task.pop("source_start", None)
                return httpx.Response(200, json={"id": "test-chat",
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(mock)}}],
                    "usage": {"total_tokens": 123}})
            if req.url.path == "/speech-to-text":
                return httpx.Response(200, json={"request_id": "test-stt", "transcript": "I need to study.", "language_code": "en-IN"})
            if req.url.path == "/text-to-speech":
                return httpx.Response(200, json={"request_id": "test-tts", "audios": ["UklGRg=="]})
            return httpx.Response(404)

        self.upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        app.state.sarvam = Sarvam(self.upstream, "test-only-key")

    def tearDown(self):
        self.client.portal.call(self.upstream.aclose)
        self.client.__exit__(None, None, None)

    def test_health_and_headers(self):
        r = self.client.get("/api/status")
        self.assertTrue(r.json()["live_configured"])
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")
        self.assertNotIn("test-only-key", r.text)

    def test_sample_no_api_call(self):
        r = self.client.post("/api/sample", json={"key": "tamil"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["source"], "fixture")
        self.assertEqual(self.requests, [])

    def test_live_analyze_contract(self):
        note, _, _ = sample("english")
        r = self.client.post("/api/analyze", json={"transcript": note, "language": "en-IN", "budget_minutes": 60})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["source"], "live")
        self.assertEqual(body["verification"]["grounded"], 3)
        self.assertEqual(body["trace"][0]["request_id"], "test-chat")
        req = self.requests[0]
        contract = json.loads(req.content)
        self.assertEqual(contract["model"], "sarvam-105b")
        self.assertEqual(contract["response_format"]["type"], "json_schema")
        self.assertEqual(req.headers["api-subscription-key"], "test-only-key")

    def test_transcribe_contract(self):
        r = self.client.post("/api/transcribe", files={"file": ("note.wav", b"RIFF", "audio/wav")})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["trace"]["model"], "saaras:v4")
        req = self.requests[0]
        self.assertIn(b"saaras:v4", req.content)
        self.assertIn(b"codemix", req.content)

    def test_speech_contract(self):
        r = self.client.post("/api/speak", json={"text": "Review your notes.", "language": "en-IN"})
        self.assertEqual(r.status_code, 200)
        contract = json.loads(self.requests[0].content)
        self.assertEqual(contract["model"], "bulbul:v4-flash")
        self.assertEqual(contract["language_code"], "en-IN")

    def test_missing_key_fails_explicitly(self):
        app.state.sarvam.key = ""
        r = self.client.post("/api/analyze", json={"transcript": "Do homework.", "language": "en-IN"})
        self.assertEqual(r.status_code, 503)
        self.assertEqual(self.requests, [])

    def test_cross_origin_rejected(self):
        r = self.client.post("/api/sample", json={"key": "english"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)

    def test_invalid_language_rejected(self):
        r = self.client.post("/api/speak", json={"text": "Hello", "language": "bad"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.requests, [])

    def test_empty_audio(self):
        r = self.client.post("/api/transcribe", files={"file": ("note.wav", b"", "audio/wav")})
        self.assertEqual(r.status_code, 422)

    def test_invalid_request_budget(self):
        r = self.client.post("/api/analyze", json={"transcript": "Study", "budget_minutes": 0})
        self.assertEqual(r.status_code, 422)

    def test_index(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("VAANI", r.text)


if __name__ == "__main__":
    unittest.main()
