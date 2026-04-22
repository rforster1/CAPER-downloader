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
