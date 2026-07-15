# CAPER-downloader
 Tool turns a manual, days-long search process into a fully automated background job that delivers a structured, zipped archive of the entire nation's HUD CAPER data.

This tool is a Nationwide HUD CAPER Pipeline designed to bypass the limitations of a manual web portal. It works through a two-phase hybrid architecture:

1. Discovery Phase (The "Mapmaker")
The tool uses a headless browser (Playwright) to simulate a human navigating the HUD CPD portal. It reaches the search interface, meticulously selects every state, grantee, and year, and then "scrapes" the deep links for every single CAPER document.

Result: It builds a master manifest (capers_manifest.json) of all 9,200+ files available across the country.

2. High-Velocity Download Phase (The "Engine")
Once it has the map, the tool switches to a multi-threaded engine to retrieve the actual files:

Parallel Processing: It runs 10 concurrent threads, downloading documents for 10 different regions at the same time to maximize speed.
Stable Transfers: It uses cURL (the industrial standard for file transfers) rather than a browser to ensure large files aren't corrupted or interrupted.
Session Refreshing: Because HUD sessions expire, a background task automatically "primes" the login every 15 minutes to keep the connection open.
Archival & Cleanup: To save your disk space, it immediately Zips each grantee's documents and Deletes the raw files as soon as that specific batch is done.

# CAPER-downloader — Usage Guide

Pulls every HUD CAPER document nationwide into zipped, per-grantee archives.

## Overview

Two steps, in order:

1. **Discover** — map every state → grantee → CAPER document link (`capers_manifest.json`)
2. **Download** — pull the actual `.docx` files and zip them per grantee (`capers_nationwide/<STATE>/<Grantee>.zip`)

Both phases are resumable: rerunning them skips anything already
completed, so it's safe to stop and restart.

## One-time setup

```bash
git clone https://github.com/rforster1/CAPER-downloader.git
cd CAPER-downloader
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

Always invoke Playwright through `python -m playwright ...` rather than the
bare `playwright` command — if you have conda's base env active alongside
the venv, the bare command can resolve to a different Python's Playwright
install than the one `main.py` actually uses, which causes the "Executable
doesn't exist" error even after installing.

Verify the browser landed before moving on:
```bash
ls ~/Library/Caches/ms-playwright/     # should show a chromium-<build> folder
```

## Step 1 — Discovery

```bash
python main.py --discover
```

Walks all 56 state/territory codes and writes `capers_manifest.json`. This
takes a while — to test on a subset first:

```bash
python main.py --discover --states NY NJ PA
```

**After it finishes**, open `capers_manifest.json` and spot-check that
states actually have documents. A state with `"discovered": true` but an
empty `"documents": []` means the page structure didn't match on that run
(a selector timeout that failed silently) — rerun discovery for just that
state to retry:

```bash
python main.py --discover --states <STATE>
```

## Step 2 — Download

```bash
python main.py --download --workers 10
```

Reads the manifest, pulls every document via curl, and zips each grantee's
files into `capers_nationwide/<STATE>/<Grantee>.zip`, deleting the raw
folder afterward. A background thread refreshes the HUD session cookie
every 15 minutes so the run doesn't fail partway through on session expiry.

`--workers` controls how many grantees download in parallel (default 10) —
lower it if you see connection errors or timeouts, raise it if your
connection can handle more concurrency.

Already-zipped grantees are skipped on rerun, so if the process is
interrupted, just run the same command again.

**Note:** if a run is interrupted mid-grantee, that grantee's raw folder
may be left on disk without a corresponding `.zip` (the zip only gets
created after all its documents finish downloading). Rerun `--download`
to let it finish and produce the zip.

## Troubleshooting quick reference

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Executable doesn't exist` after `playwright install chromium` | Bare `playwright` command resolved to a different Python env (e.g. conda base) than the venv | Use `python -m playwright install chromium`; run `conda deactivate` if `(base)` is still active alongside `(venv)` |
| A state shows `"documents": []` in the manifest | Selector timeout on that state's page, caught and skipped silently | Rerun `--discover --states <STATE>` |
| Grantee zip missing after a run | Download interrupted before that grantee's zip was created | Rerun `--download` |
| `curl: command not found` during download | curl not on PATH | Confirm with `curl --version`; standard on Mac/Linux and Windows 10+, but verify |

