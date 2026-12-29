# VAANI — Make the next move.

**Sarvam Year-End Hackathon 2026 · Stop Procrastinating**

Students often have a noisy mental list of assignments, revision, errands and maybe-later ideas. Turning that list into a schedule can itself become procrastination. VAANI converts a spoken, multilingual note into a reviewable action ledger and a time-boxed starter plan — without silently treating every sentence as a commitment.

**[Try the public browser-only preview](https://rohithsuresh21.github.io/VAANI-Sarvam-Hackathon/)** · **[Watch the working demo](https://drive.google.com/file/d/1cz7SMciIVMh1is12mBEf9BfngqZrCmxp/view?usp=drivesdk)**


## How it works

1. Record, upload or type a note, including code-mixed language.
2. Review and edit the transcript. A transcription error is correctable before planning.
3. Build a draft. Each proposed action is linked to its exact source text; conditional, cancelled, completed and unclear commitments can be withheld.
4. Choose a time budget, review the suggested starter blocks and confirm only the actions you intend to start.
5. Listen to the optional read-back and run the local focus timer.

VAANI never silently executes a task, sends a message or changes a calendar. Confirmed plans stay in browser-local storage. Live inference sends the selected speech/text to Sarvam; keyless mode uses local server rules. Prepared examples are labeled fixtures.

## Sarvam integrations

| Product | Role |
|---|---|
| **Saaras v4** (`saaras:v4`) | Code-mixed speech-to-text for uploaded/recorded audio. |
| **Sarvam 105B** (`sarvam-105b`) | Structured action extraction, linked to transcript spans. |
| **Bulbul v4 Flash** (`bulbul:v4-flash`) | Optional spoken summary of the draft. |

```text
Voice / file ── Saaras ──> editable transcript <── typed note
                                  │
                    span segmentation + exact offsets
                                  │
                      Sarvam 105B structured draft
                                  │
                       schema / evidence validation
                         │                    │
                    withheld spans      supported tasks
                         └──── source ledger ───┘
                                  │
                   discrete time-budget optimization
                                  │
                    explicit review and confirmation
                           │                │
                      focus timer       Bulbul audio
```

The evidence layer checks Unicode offsets, date conflicts, revisions, cancellations and ambiguous expressions; it provides auditable grounds for review, not semantic guarantees. The planner solves a bounded multiple-choice dynamic program over at most 16 actions and a 180-minute budget: select zero or one 5–25 minute starter block per eligible action. Its priority/coverage utility has diminishing returns for longer blocks, and preference changes replan locally without another model call. Live requests use a pooled client, bounded concurrency, alternate-format recovery and in-flight deduplication, with explicit local recovery attribution.

## Public preview

The dependency-free browser-only preview is in `docs/`. It reuses the prototype UI and provides a small JavaScript rule adapter, exact source offsets, the same discrete planner, and local confirmation/timer. It does **not** make live Sarvam calls; the video shows actual Sarvam inference, and the full Python server below enables live audio/analysis. The preview rule adapter is not a complete semantic equivalent of the Python engine.

Run `node tests/test_browser_preview.cjs` to verify core local scenarios. The JS planner matched the Python planner in 100/100 seeded cases.

## Run locally

Python 3.12 recommended. No account or API key is needed to test the typed workflow or prepared examples. A private Sarvam subscription key from [Indus](https://indus.sarvam.ai) is required for live voice and model inference.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Optionally set SARVAM_API_KEY in .env privately.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Try a prepared example or paste: “I need to submit my lab report today. I need to revise calculus tomorrow. I might watch a movie.” Select 30 minutes and click Build Draft. For live mode with a configured key, use the microphone or upload your own clip. An explicitly synthetic sample is provided at `demo/synthetic-voice-note.wav`. Never commit the real .env.

Docker (after creating .env):

```bash
docker build -t vaani .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 vaani
```

## Evidence and evaluation

| Verification | Observed result |
|---|---:|
| Python backend/engine tests (re-run from final source) | 48/48 passed |
| Earlier Chromium keyless regression checks | 25 passed |
| Earlier live-provider browser checks | 10 passed |
| Earlier capture capability regression checks | 12 passed |
| Authored 41-case anchor precision / recall, local rules | 100% / 100% |
| Separate untouched 12-note stress set, live hybrid | 12/13 expected anchors; 3 extra |
| Matched desktop first-use browser-agent audit | 5 → 4 clicks; 1 → 0 blocked interactions |

The authored development set is not an independent accuracy benchmark. The stress set exposes recall and precision limitations; the matched audit was scripted browser automation, not a human usability study. See [technical review](V2_TECHNICAL_REVIEW.md), [audit details](CHECKPOINT_3_AUTOMATED_REVIEW.md), `evaluation/` and `evidence/final/`.

The actual voice demo produced two supported actions and withheld a conditional movie idea. Saaras returned “Skycross” instead of “calculus”; editing the transcript restored the intended input. The recorded provider-call traces were 6,912 ms (Saaras) and 625 ms (105B), one run only. This demonstrates why a review layer matters. The demo uses the actual voice workflow and a separately generated Bulbul guide; the supplemental browser audit is also visible.

## Verify

```bash
python -m unittest discover -s tests -v
python -m compileall -q app
npm ci
npm test
npm run check
node tests/test_browser_preview.cjs
python scripts/evaluate_regression.py --cases evaluation/v2_regression_cases.json
```

For Chromium checks, install `requirements-dev.txt`, run `python -m playwright install chromium`, start VAANI, then run `python tests/browser_v2.py --url http://127.0.0.1:8000` and `python tests/browser_cp3.py --url http://127.0.0.1:8000`. Live evaluation needs a valid private key and consumes provider quota. Hosted CI passed Python, frontend DOM, and real Chromium smoke checks on the published source: [Verification run](https://github.com/rohithsuresh21/VAANI-Sarvam-Hackathon/actions/runs/52563652208).

## Limits and scope

The full Sarvam prototype is single-user and locally runnable; the public preview is browser-only, not an authenticated credential-backed service. Some indirect commitments, Indic expressions and relative dates remain hard; source-offset validity is not semantic correctness. Estimated urgency and effort are heuristic. The planner optimizes its defined objective, not real-world productivity outcomes. No broad human usability or speech-error-rate benchmark has been completed. Browser tests covered Chromium; the packaging host had no working local Chromium binary, but hosted CI successfully installed Chromium and passed its real-browser smoke tests. The deployed browser preview was separately exercised from note to confirmed focus timer. A public credential-backed deployment would require HTTPS, authentication, per-user quotas and abuse controls.

Self-hosted Manrope, Newsreader and Noto fonts include their SIL Open Font License notices. All audio and video evidence is separate from the source; no raw participant speech or private credential is checked in.

## References
- [Sarvam speech-to-text](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api)
- [Sarvam chat completions](https://docs.sarvam.ai/api/token-factory/chat-completions)
- [Sarvam text-to-speech](https://docs.sarvam.ai/api-reference/text-to-speech/convert)
