# Extracted prototype package validation

- The ZIP was extracted into a fresh directory and every tracked source SHA-256 matched the Git revision in its manifest.
- Python unittest: 48/48 passed from the extracted files after clearing execution-host proxy variables for keyless local testing.
- Frontend DOM simulation: passed from the extracted package, using existing installed project development dependencies.
- JavaScript syntax check: passed.
- Packaged index and API status returned HTTP 200. An actual local preview returned HTTP 200, two tasks, one withheld conditional span and a 30-minute budget.
- Earlier real Chromium checks and recordings are included in the evidence tree. A fresh browser rerun could not start because the current execution host's Chromium binary was not installed; this is an environment limitation, not a new application assertion.
- Credential-pattern scan, ZIP CRC and SHA-256 manifest verification passed. No .env, .git, dependency directory, or original raw developer speech files are included.
- The packaged source is the tested checkpoint revision, not a newly deployed service. Live mode requires a private Sarvam key and network access.
