# VAANI — Checkpoint 3: supplemental first-use audit

**Track:** Stop Procrastinating  
**Date:** 27 December 2026  
**Submission deadline:** 11:59 PM IST  
**Official form:** https://tally.so/r/X5qPvY

> This is evidence of a real automated browser audit, not a human stranger test. No human participant, human feedback, or human consent is represented. The official checkpoint still requires a consenting first-time user unless the organizers explicitly approve an alternative.

## Objective

VAANI turns a user's own multilingual note into a reviewable action ledger and manageable focus plan. The audit asks whether a first-time interaction policy can start a focus session without calling private endpoints or using a pre-built example.

## Method

Two deterministic, goal-directed personas interact with a real Chromium browser through visible semantic controls and their accessible labels. The desktop persona prefers voice and falls back to typing when capture is unavailable; the mobile persona starts with typing. Each run starts with a fresh browser context.

The input is identical for both desktop runs: “I need to submit my lab report today. I need to revise calculus tomorrow. I might watch a movie.” The agent chooses 30 minutes, reviews the generated draft, confirms actions and starts a block. The observer logs the actual UI actions, provider provenance, network response status, observed blockers and goal checks. A diagnostic pointer ring makes actual clicks visible in the recording.

This agent is an explicit scripted usability policy, not an LLM, human impersonation, or unrestricted autonomous user. It knows the task and seeks visible controls by accessible role/name; it cannot establish that a human understands the product.

## Finding and fix

The original V2 app displayed an enabled “Record a note” button in local mode even though capture required an API key. A real click produced “Configure the server API key to enable live recording.” The agent recovered via the editable text route.

The updated app starts with audio controls disabled while checking status, enables them only when the server reports live configuration, and keeps them disabled when local or busy. An adjacent explanation directs users to the typed path. The inactive voice timer is hidden in local mode so it does not imply that capture is in progress. The description is programmatically associated with the controls.

The change preserves VAANI's existing analysis logic and original editorial design. No additional model call, external runtime library, or new network dependency was introduced for the interface fix.

## Measured results

| Actual agent run | Viewport | Clicks | Blocked interactions | Goal |
|---|---|---:|---:|---|
| V2 before, voice-first | 1280 × 900 | 5 | 1 | Completed after fallback |
| CP3 after, voice-first | 1280 × 900 | 4 | 0 | Completed |
| CP3 after, mobile-typed | 390 × 844 | 4 | 0 | Completed |

For the matched desktop policy, **20% fewer logged click actions** (5 to 4) and **one fewer blocked interaction**. The selected focus budget is recorded separately from clicks; typing and dropdown selection are not counted as click actions. The 3/3 completion result is only descriptive of these three deterministic runs. There is no inference about human completion rate, population-level usability, or speed. Browser timing contains intentional pauses, so it is not a latency benchmark.

### Validation
- 48/48 Python backend and engine tests passed.
- 25/25 existing real Chromium browser regression checks passed.
- 12/12 new Chromium capability checks passed (includes mobile overflow, local provenance, and configured-live control state).
- Frontend DOM interaction regression and JS syntax check passed.
- All three agent sessions completed, with no uncaught browser errors and no horizontal overflow.
- Configured-live controls were verified against a mocked status response. Checkpoint 3 runs were local/no-key; no new genuine Sarvam inference call is claimed. Prior V2 live validation remains separate historical evidence.
- GitHub Actions workflow now includes the new browser regression and two agent policies. Local runs passed; hosted GitHub Actions execution was not performed.

## Recording

**Supplemental video:** VAANI-Checkpoint3-Agent-Audit.mp4 — 43.07 s, H.264/AAC, 1920 × 1080, 30 fps. Actual desktop recordings before/after, actual side-by-side capture screenshots, mobile excerpt, project-derived Newsreader and Manrope fonts, and an original generated instrumental transition cue.

The raw recordings are retained. The edited sequence includes explanatory cards and fades; there is no human audio or simulated participant. The final video has an explicit persistent automated-agent label and is not to be submitted as a genuine stranger recording.

Private Drive copy (checksum verified): https://drive.google.com/file/d/1acl6IHM9L6W19fHEsS3stVl5DkPQnw0N/view?usp=drivesdk
The connector confirms it is not shared. If the organizers approve supplemental evidence, manually choose Anyone with the link → Viewer and verify in Incognito.

## Reproduce

From the updated project folder, launch with `START-VAANI.cmd` (Windows) or `bash START-VAANI.sh` (Linux/macOS). Without a key, local draft mode is honest and usable. For developer testing:

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

In a second terminal:

```sh
python scripts/stranger_agent.py --url http://127.0.0.1:8765 --version checkpoint3-fix --persona voice-first --output recordings/fixed
python scripts/stranger_agent.py --url http://127.0.0.1:8765 --version checkpoint3-fix --persona mobile-typed --output recordings/mobile
python tests/browser_cp3.py --url http://127.0.0.1:8765 --output recordings/regression
python tests/browser_v2.py --url http://127.0.0.1:8765
python -m unittest discover -s tests -v
npm ci
npm test
npm run check
```

Selected non-recording evidence is available under `evidence/final/`; raw recordings and private packaging artifacts are not included in this public repository. Baseline was V2 revision 828de45 plus the setup-only launcher revision a79f847. The updated source is isolated from previous V2 deliverables. The rendered evidence is the public MP4 linked from the README. The optional original rendering script is provided as reference, but its raw recording and transition-cue inputs are not included.

## Official checkpoint: remaining step

The organizers ask for an actual person who has never seen the project, the person's unassisted experience, permission to record, a recording accessible by link, the observed difficulty/surprise and an improvement justified by that observation.

Use the separate baseline test kit and observer guide to capture a genuine first-use session. If the same issue is observed, the implemented fix can be shown; otherwise record and address the real observation independently. The genuine participant's role, consent, assistance, and feedback cannot be filled in yet. The automated audit adds credible engineering evidence, but does not replace that requirement. Do not invent a human participant.

If no stranger is available, ask the organizers whether explicitly labeled automated evidence can be accepted before submitting it.

The prior V2 package, original submission and prior video were preserved. Neither a public GitHub repository nor an official Checkpoint 3 form submission was created.
