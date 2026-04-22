import os
import json
import time
from playwright.sync_api import sync_playwright

class HOPWADiscovery:
    """Handles the discovery and mapping of HOPWA CAPER documents across all US states and territories."""
    
    STATE_CODES = [
        'AL', 'AK', 'AS', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL', 'GA', 'GU', 'HI', 'ID', 'IL', 'IN', 'IA', 
        'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 
        'ND', 'MP', 'OH', 'OK', 'OR', 'PW', 'PA', 'PR', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VI', 'VA', 'WA', 
        'WV', 'WI', 'WY'
    ]

    def __init__(self, manifest_path="capers_manifest.json", cookies_path="session_cookies.json"):
        self.manifest_path = manifest_path
        self.cookies_path = cookies_path

    def load_manifest(self):
        if os.path.exists(self.manifest_path):
            with open(self.manifest_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def save_manifest(self, manifest):
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)

    def run(self, states=None):
        """Iterates through states and builds the document manifest."""
        manifest = self.load_manifest()
        target_states = states if states else self.STATE_CODES
        
        with sync_playwright() as p:
            print("Launching discovery browser...")
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36")
            page = context.new_page()
            
            for state in target_states:
                if state in manifest and manifest[state].get("discovered", False):
                    print(f"Skipping {state} (already mapped).")
                    continue
                    
                print(f"Mapping State: {state}")
                page.goto("https://cpd.hud.gov/cpd-public/consolidated-plans", wait_until="domcontentloaded")
                
                try:
                    page.wait_for_function("document.querySelectorAll('select#StateCode option').length > 10")
                except:
                    print(f"  Timeout waiting for HUD interface for {state}.")
                    continue

                # Select State
                state_select = page.locator("select#StateCode")
                options = page.evaluate('''() => Array.from(document.querySelector('select#StateCode').options).map(o => ({text: o.innerText, value: o.value}))''')
                target = next((o for o in options if f": {state}" in o['value'] or state == o['value']), None)
                if not target:
                    print(f"  Option for {state} not found.")
                    continue
                state_select.select_option(value=target['value'])
                
                # Configure Filters (All Grantees, All Years, CAPERs only)
                page.evaluate('''() => {
                    const btn = document.querySelector('button[aria-controls="collapseOne"]');
                    if (btn) btn.click();
                    
                    setTimeout(() => {
                        const selectAllGrantees = document.querySelector('div#collapseOne a.btnselect_selectall');
                        if (selectAllGrantees) selectAllGrantees.click();
                        
                        const selectAllYears = document.querySelector('fieldset a.btnselect_selectall');
                        if (selectAllYears) selectAllYears.click();
                        
                        const caperCheckbox = document.querySelector('input#filter_plan_type_CAPER');
                        if (caperCheckbox) {
                            caperCheckbox.checked = true;
                            caperCheckbox.dispatchEvent(new Event('change', { bubbles: true }));
                        }
                    }, 500);
                }''')
                
                time.sleep(3)
                page.locator("input.btn-primary[type='submit']").click(force=True)
                
                state_docs = []
                page_num = 1
                
                while True:
                    print(f"  Scraping Page {page_num}...")
                    try:
                        page.wait_for_selector("div#search-results", timeout=20000)
                    except:
                        break
                    
                    # Extract document details
                    page_docs = page.evaluate('''() => {
                        const results = [];
                        const sections = document.querySelectorAll('div#search-results > div > div');
                        sections.forEach(sec => {
                            const granteeNode = sec.querySelector('h5');
                            if (!granteeNode) return;
                            const grantee = granteeNode.innerText.trim();
                            
                            const links = sec.querySelectorAll('a[href*="/api/con-plans/downloads/"]');
                            links.forEach(l => {
                                results.push({
                                    grantee: grantee,
                                    text: l.innerText.trim(),
                                    url: l.href
                                });
                            });
                        });
                        return results;
                    }''')
                    state_docs.extend(page_docs)
                    
                    # Pagination traversal
                    next_btn = page.locator("button[aria-label='Go To Next Page']")
                    if next_btn.is_visible() and not next_btn.is_disabled():
                        next_btn.click(force=True)
                        page_num += 1
                        time.sleep(2)
                    else:
                        break
                
                manifest[state] = {
                    "discovered": True,
                    "timestamp": time.ctime(),
                    "documents": state_docs
                }
                self.save_manifest(manifest)
                
                # Save session cookies for the downloader
                cookies = context.cookies()
                with open(self.cookies_path, "w", encoding='utf-8') as f:
                    json.dump(cookies, f)
                    
                print(f"  Finished {state}: Found {len(state_docs)} reports.")
            
            print("Nationwide Discovery Complete.")
            browser.close()
