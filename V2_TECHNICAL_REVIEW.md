# VAANI V2
## Technical upgrade and validation

**26 December 2026 · Sarvam Year-End Hackathon · Stop Procrastinating**

### Decision
Retain the original voice-to-action concept, but make the app a **source-grounded intent ledger** rather than a generic to-do generator. The user can see what the system heard, which phrases became commitments, why others were withheld, and how a limited time budget was allocated. The original Checkpoint 2 artifacts were not modified.

### Highest-impact changes

| Weakness in V1 | V2 implementation |
|---|---|
| Repeated text lost its actual offsets | Unicode source-span records with stable IDs and exact start/end; ambiguous repeated fallback quotes are rejected. Bidirectional task/ledger references. |
| Negation and corrections could become false commitments | Conservative status checks for withdrawn, conditional, completed, reported and instruction-like spans; strong later cancellations and explicit date revisions trigger abstention. |
| Dates could be truncated or misattached | Longest date phrase, supported relative-day parsing, multiple-date checks, calendar day separated from time-of-day; no invented calendar date. |
| Greedy schedule overfilled early priorities | Bounded multiple-choice dynamic programming, excluding unresolved actions. Replan instantly on selected tasks or time budget without calling Sarvam. |
| Repeated concurrent requests waste credits | Hash-keyed in-flight deduplication, no retained result cache, four-call gate with bounded wait, max 32 distinct in-flight analyses. |
| Keyless preview only worked for fixtures | Arbitrary typed notes can use local server rules; prepared examples and Sarvam results are labeled separately. |
| Approved tasks survived reload, approved plan did not | Device-local confirmed actions and latest approved focus plan survive reload. |
| Browser visual testing unavailable | Actual Chromium 143 desktop/mobile interaction tests, live provider workflow and a real 15-second accelerated browser recording. |

### Results

| Metric | Original | Revised |
|---|---:|---:|
| Python unit/API tests | 28 | 48 |
| Actual browser interaction checks / live browser checks | unavailable | 25 / 10 |
| Development 41-case expected anchors | 44 | 44 |
| Matching anchors | 41 | 44 |
| Unexpected anchors | 10 | 0 |
| Anchor precision | 80.4% | 100% |
| Anchor recall | 93.2% | 100% |
| Exact calendar due date on matching anchors | 38/41 | 44/44 |
| Additional 14-case challenge set | 9/15 | 15/15 |
| Six-note live smoke anchors | 9/9 | 9/9 |
| Six-note live smoke accepted Sarvam / rule tasks | 3 / 6 | 9 / 0 |
| Six-note live median HTTP ms | 959 | 789 |

The first two datasets are **development cases used to refine rules**. The precision/recall numbers use one-to-one case-insensitive source anchors, not semantic task accuracy. V2's local median computation is approximately 0.14 ms versus 0.02 ms in V1; extra verification work has a measurable cost. Six live latency observations are too few to claim a general speedup.

#### Untouched stress set: 12 additional notes
Local rules: V2 matched 7/13 anchors, one unexpected; V1 matched 8/13, five unexpected. Precision increased from 61.5% to 87.5%; recall fell from 61.5% to 53.8%. Exact due dates: 5/7 V2 versus 6/8 baseline. The system favors precision at the cost of missing less explicit intentions.

Real live hybrid pipeline on the same stress set: 12/12 HTTP successes, 12/13 anchors matched, three unexpected, 11 model-matched anchors and one rule-matched anchor, 10/12 exact due dates, 708 ms median HTTP latency. This is still a small synthetic sample; even a perfectly grounded substring can support an incorrect action title.

#### Performance mechanisms
- Eight simultaneous identical requests against the mocked HTTP integration produced **one** provider request; seven callers shared its result. A separate 12-caller unit test confirms one execution and cleanup. This verifies coalescing, not live production load capacity.
- On an illustrative 30-minute example, the old greedy plan starts two actions; the optimizer starts three, with utility 11,250 → 14,000 under the new objective. The exact DP is checked against brute-force enumeration on a small problem. This is heuristic utility, not real productivity.
- All three provider integrations were exercised in a real Chromium session. The synthetic English note was transcribed as “Today I need to revise DSA and submit my lab report tomorrow.” Sarvam returned both actions with exact source offsets and due dates; Bulbul produced a WAV displayed in the browser audio player. Provider-reported stage latencies were 5,117 ms, 870 ms, and 2,293 ms respectively. The capture was accelerated from 24.56 to 15.00 seconds; no provider timing was changed.

### Interface decisions
Warm off-white workspace, ink/forest green text, muted terracotta for withheld text, editorial Newsreader headings and Manrope interface copy. Self-hosted Noto Sans Tamil/Devanagari for mixed-script notes. The ledger is a functional audit surface, not decoration; the read-back and confirmation controls remain near the draft. Mobile panels stack without horizontal overflow at 390px and 320px. The real browser checks include fixture/local provenance, source navigation, selection-driven replan, budget, approval, timer, export, reload persistence, and ambiguous Hindi review. There were no console errors in the observed tests.

### Remaining limitations and submission risk
1. The local parser is conservative and cannot interpret every natural-language intent. On the stress set it missed six anchors; the live hybrid still produced three unexpected actions and missed one. Semantic correctness and effort estimates require human review.
2. The speech test is synthetic, not a verified corpus of real speakers or regional accents. No physical microphone or human WER test was completed. User-editable ASR remains necessary.
3. Dates are calendar-day suggestions only. Complex time/date revision and multiple linguistic forms remain unresolved. No automated calendar or real-world task execution.
4. No public authenticated deployment or GitHub Actions run was verified; the local CI recipe includes real Chromium. Browser testing was Chromium only, not Safari/Firefox or a full accessibility audit.
5. The requested Windows-only `anti-ui-slop` skill was not available in the execution environment and had not yet been uploaded at the time of validation. Available frontend app-builder/testing and visualization critique skill guidance was applied instead. The exact requested skill can be applied in a further isolated review when supplied.
6. Do not publish the API key. The previous recording and source archive remain intact. The upgraded 15-second MP4 must be shared with “Anyone with the link” or published through an authorized public repository before the form is submitted.

### Evidence map
- `evaluation/v2_regression_report.json`, `v2_challenge_report.json`, `v2_stress_report.json`
- `evaluation/v2_live_report.json`, `v2_live_stress_report.json`
- `evaluation/browser/report.json`, desktop/mobile screenshots
- `evaluation/live-browser/live-browser-report.json`, actual browser recording and live trace screenshot
- `evaluation/planner_comparison.json`
- `demo/VAANI-V2-Live-Browser-15s.mp4`

All metrics are reproducible from source in the upgraded archive. This is an AI-assisted engineering project, with actual tests and actual provider traces; no competition outcome is guaranteed.
