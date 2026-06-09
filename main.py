import json
import os
import logging
from scraper.proxy_manager import ProxyManager
from scraper.captcha_solver import CaptchaSolver
from scraper.engine import ScrapingEngine

# Set up logging to show execution flow clearly in console
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("MainDemo")

def run_scraper_demo():
    print("=" * 60)
    print("       ROTATING PROXY WEB SCRAPER DEMO STARTED")
    print("=" * 60)

    # 1. Initialize Proxy Manager
    logger.info("Initializing Proxy Manager...")
    # We set fail_threshold=2 to demonstrate quicker failovers in tests/demos
    proxy_manager = ProxyManager(fail_threshold=2)

    # 2. Fetch free proxies programmatically
    logger.info("Sourcing public free proxies...")
    proxy_manager.fetch_free_proxies()

    # If public APIs returned zero (sometimes GitHub lists or APIs fail rate limits),
    # let's add a few fallback proxies for demonstration.
    if len(proxy_manager.proxies) == 0:
        logger.info("Public lists empty. Loading mock fallback proxies...")
        proxy_manager.add_proxy("http://192.168.1.1:8080")
        proxy_manager.add_proxy("socks5://user:pass@10.0.0.1:1080")
        proxy_manager.add_proxy("http://185.190.140.10:80")

    # 3. Validate a subset of proxies (limiting count for speed in demo)
    logger.info("Validating proxy health (anonymity & speed)...")
    # For demo purposes, we only validate the first 5 proxies to save time
    proxies_to_test = proxy_manager.proxies[:5]
    proxy_manager.proxies = proxies_to_test
    proxy_manager.validate_all_proxies(timeout=4)

    # Print current active proxies
    active_proxies = proxy_manager.get_active_proxies()
    print("\n--- ACTIVE PROXY LIST ---")
    for idx, p in enumerate(active_proxies):
        print(f"{idx+1}. {p}")
    print("-" * 30 + "\n")

    # 4. Initialize CAPTCHA Solver (using Mock for safety and local testing)
    captcha_solver = CaptchaSolver(provider="mock")

    # 5. Initialize the core Scraping Engine
    engine = ScrapingEngine(
        proxy_manager=proxy_manager,
        captcha_solver=captcha_solver,
        max_retries=3,
        proxy_strategy="random"
    )

    # Target URLs for scraping demonstration
    # We use httpbin as a safe, ethical target to view reflection of headers/IPs
    target_url = "https://httpbin.org/headers"
    target_ip_url = "https://httpbin.org/ip"

    # Extraction rules using simple CSS selectors
    # httpbin/html has a standard title and content
    extraction_rules = {
        "title": "h1",
        "intro": "p"
    }

    # 6. Execute Scraping Tasks
    logger.info(f"Targeting URL to inspect rotated client headers: {target_url}")
    try:
        header_data = engine.scrape(target_url)
        # Parse the JSON string response from httpbin
        headers_reflected = json.loads(header_data.get("html", "{}")).get("headers", {})
        
        print("\nReflected Headers (Demonstrating rotated User-Agents & Fingerprints):")
        print(json.dumps(headers_reflected, indent=4))
    except Exception as e:
        logger.error(f"Demo request to inspect headers failed: {e}")

    logger.info(f"Targeting HTML URL to test selector parsing: https://httpbin.org/html")
    try:
        parsed_data = engine.scrape("https://httpbin.org/html", extraction_rules=extraction_rules)
        print("\nExtracted Structured Data:")
        print(json.dumps(parsed_data, indent=4))
        
        # Save structured data to disk
        output_file = "scraped_data.json"
        with open(output_file, "w") as f:
            json.dump(parsed_data, f, indent=4)
        logger.info(f"Structured results saved successfully to {os.path.abspath(output_file)}")
    except Exception as e:
        logger.error(f"Demo request to extract HTML data failed: {e}")

    # 7. Demo CAPTCHA solver routing
    print("\nDemonstrating Captcha Solver Routing Flow:")
    solver = CaptchaSolver(provider="mock")
    # Simulate recaptcha solve
    token = solver.solve_recaptcha(site_key="6LeOeOzUAAAAANqdN...", page_url="https://example.com")
    print(f"Acquired Solution Token: {token}")

    print("\n" + "=" * 60)
    print("             DEMO EXECUTION COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    run_scraper_demo()
