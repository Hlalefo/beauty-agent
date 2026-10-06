# scrapers/bio_link_scraper.py
import re
import urllib.parse
from playwright.sync_api import sync_playwright

def extract_phone_from_bio_link(url: str) -> str | None:
    if not url or "http" not in url:
        return None
        
    print(f"🕸️ Launching headless browser for bio link: {url}")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
            hrefs = page.locator("a").evaluate_all("elements => elements.map(e => e.href)")

            for href in hrefs:
                if "wa.me" in href or "api.whatsapp.com" in href or "://whatsapp.com" in href:
                    decoded = urllib.parse.unquote(href)
                    numbers = re.findall(r'\d+', decoded)
                    for num in numbers:
                        if len(num) >= 9 and (num.startswith("27") or num.startswith("0")):
                            return f"+27{num[1:]}" if num.startswith("0") else f"+{num}"
                
                if href.startswith("tel:"):
                    raw_phone = href.replace("tel:", "").strip()
                    clean_num = re.sub(r'\D', '', raw_phone)
                    return f"+27{clean_num[1:]}" if clean_num.startswith("0") else f"+{clean_num}"
            return None
        except Exception as e:
            print(f" Playwright execution skipped or failed: {e}")
            return None
        finally:
            browser.close()
