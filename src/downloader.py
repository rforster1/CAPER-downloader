import os
import json
import subprocess
import time
import random
import urllib.parse
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright

class HOPWADownloader:
    """Orchestrates the parallel download and compression of HOPWA CAPER documents."""
    
    def __init__(self, manifest_path="capers_manifest.json", 
                 cookies_path="session_cookies.json", 
                 base_dir="capers_nationwide",
                 max_workers=10):
        self.manifest_path = manifest_path
        self.cookies_path = cookies_path
        self.base_dir = base_dir
        self.max_workers = max_workers
        self.cookie_lock = threading.Lock()
        self.user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"

    def load_json(self, path):
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def build_cookie_string(self, cookies):
        return "; ".join([f"{c['name']}={c['value']}" for c in cookies])

    def refresh_session_loop(self, interval_mins=15):
        """Periodically refreshes the HUD session in a background thread."""
        while True:
            print(f"[Refresher] [{time.ctime()}] Refreshing HUD session...")
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    context = browser.new_context(user_agent=self.user_agent)
                    page = context.new_page()
                    page.goto("https://cpd.hud.gov/cpd-public/consolidated-plans", wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_selector("select#StateCode", timeout=30000)
                    
                    new_cookies = context.cookies()
                    if new_cookies:
                        with self.cookie_lock:
                            with open(self.cookies_path, "w", encoding='utf-8') as f:
                                json.dump(new_cookies, f)
                        print(f"[Refresher] Successfully refreshed {len(new_cookies)} cookies.")
                    browser.close()
            except Exception as e:
                print(f"[Refresher] Refresh Error: {e}")
            
            time.sleep(interval_mins * 60)

    def download_grantee(self, state, grantee_name, docs):
        """Worker function: Downloads documents for one grantee and zips the results."""
        state_dir = os.path.join(self.base_dir, state)
        grantee_slug = grantee_name.replace("/", "_").replace(" ", "_").replace(".", "_")
        grantee_dir = os.path.join(state_dir, grantee_slug)
        zip_path = f"{grantee_dir}.zip"
        
        if os.path.exists(zip_path):
            return 0

        os.makedirs(grantee_dir, exist_ok=True)
        
        with self.cookie_lock:
            cookies = self.load_json(self.cookies_path)
        cookie_str = self.build_cookie_string(cookies)
        
        download_count = 0
        for doc in docs:
            parsed_url = urllib.parse.urlparse(doc['url'])
            query_params = urllib.parse.parse_qs(parsed_url.query)
            original_filename = query_params.get("fileName", [f"{doc['text'].replace(' ', '_')}.docx"])[0]
            original_filename = "".join(x for x in original_filename if x.isalnum() or x in "._- ")
            
            dest_path = os.path.join(grantee_dir, original_filename)
            if os.path.exists(dest_path):
                continue
                
            curl_cmd = [
                "curl", "-L", "-s",
                "-H", f"Cookie: {cookie_str}",
                "-H", f"User-Agent: {self.user_agent}",
                "--connect-timeout", "10",
                "--retry", "3",
                "-o", dest_path,
                doc['url']
            ]
            
            try:
                subprocess.run(curl_cmd, check=True, timeout=180)
                if os.path.exists(dest_path) and os.path.getsize(dest_path) > 1000:
                    download_count += 1
            except:
                pass
            
            time.sleep(random.uniform(0.1, 0.3))
        
        # Cleanup and Compression
        try:
            if any(os.scandir(grantee_dir)):
                shutil.make_archive(grantee_dir, 'zip', grantee_dir)
                shutil.rmtree(grantee_dir)
                print(f"[{state}] Processed & Zipped: {grantee_name} ({download_count} docs)")
            else:
                shutil.rmtree(grantee_dir)
        except Exception as e:
            print(f"[{state}] Cleanup Error for {grantee_name}: {e}")
            
        return download_count

    def run(self):
        """Master orchestrator for the parallel download phase."""
        manifest = self.load_json(self.manifest_path)
        if not manifest:
            print("Error: Manifest missing. Run discovery first.")
            return
            
        os.makedirs(self.base_dir, exist_ok=True)
        
        # Start the automated session refresher
        threading.Thread(target=self.refresh_session_loop, daemon=True).start()
        time.sleep(5) # Brief pause for initial session

        # Flatten manifest for processing
        tasks = []
        for state, data in manifest.items():
            if not data.get("discovered"): continue
            grantees = {}
            for doc in data['documents']:
                gn = doc['grantee']
                if gn not in grantees: grantees[gn] = []
                grantees[gn].append(doc)
            for gn, docs in grantees.items():
                tasks.append((state, gn, docs))

        random.shuffle(tasks)
        print(f"Starting High-Velocity Download Pipeline ({self.max_workers} threads, {len(tasks)} grantees)...")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            total_downloaded = sum(executor.map(lambda t: self.download_grantee(*t), tasks))
            
        print(f"Pipeline Complete. Total docs acquired: {total_downloaded}")
