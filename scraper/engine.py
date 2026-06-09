import requests
import backoff
import time
import logging
from typing import Optional, Dict, Any, Callable
from scraper.proxy_manager import ProxyManager, Proxy
from scraper.stealth import StealthManager
from scraper.captcha_solver import CaptchaSolver
from scraper.parser import HtmlParser

logger = logging.getLogger("ScrapingEngine")

class ScrapingEngine:
    def __init__(
        self,
        proxy_manager: Optional[ProxyManager] = None,
        captcha_solver: Optional[CaptchaSolver] = None,
        max_retries: int = 5,
        default_timeout: int = 10,
        proxy_strategy: str = "random"
    ):
        self.proxy_manager = proxy_manager or ProxyManager()
        self.captcha_solver = captcha_solver or CaptchaSolver()
        self.max_retries = max_retries
        self.default_timeout = default_timeout
        self.proxy_strategy = proxy_strategy
        self.session = requests.Session()

    def _execute_request_with_backoff(self, url: str, headers: Dict[str, str], proxies: Optional[Dict[str, str]], timeout: int) -> requests.Response:
        """
        Inner request wrapper configured with backoff on specific retriable statuses or exceptions.
        We handle 429, 502, 503, 504 here using backoff.
        """
        # backoff will decorate this lambda to retry only on HTTPError (for status codes 429, 502, 503, 504)
        @backoff.on_exception(
            backoff.expo,
            requests.exceptions.HTTPError,
            max_tries=self.max_retries,
            jitter=backoff.full_jitter,
            giveup=lambda e: getattr(e, 'response', None) is not None and e.response.status_code not in [429, 502, 503, 504]
        )
        def _send():
            resp = self.session.get(url, headers=headers, proxies=proxies, timeout=timeout)
            
            # If rate limited or service unavailable, raise HTTPError to trigger backoff
            if resp.status_code in [429, 502, 503, 504]:
                logger.warning(f"Received HTTP {resp.status_code}. Triggering exponential backoff...")
                resp.raise_for_status()
                
            return resp

        return _send()

    def scrape(self, url: str, parse_func: Optional[Callable[[str], Dict[str, Any]]] = None, extraction_rules: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Execute request using proxy rotation, stealth headers, cookie handling, and captcha solving.
        """
        attempt = 0
        last_exception = None
        
        while attempt < self.max_retries:
            attempt += 1
            proxy: Optional[Proxy] = self.proxy_manager.get_proxy(strategy=self.proxy_strategy)
            
            proxies_dict = None
            if proxy:
                proxies_dict = {
                    "http": proxy.url,
                    "https": proxy.url
                }
                logger.info(f"Attempt {attempt}/{self.max_retries}: Scraping via proxy {proxy.url}")
            else:
                logger.info(f"Attempt {attempt}/{self.max_retries}: Scraping with direct connection (no proxies)")
                
            headers = StealthManager.get_random_headers()
            start_time = time.time()
            
            try:
                # Add human-like latency before sending request to simulate browser behaviour
                StealthManager.wait_human_delay(0.5, 2.0)
                
                # Execute request with exponential backoff on server errors/rate-limits
                response = self._execute_request_with_backoff(
                    url=url,
                    headers=headers,
                    proxies=proxies_dict,
                    timeout=self.default_timeout
                )
                
                latency = time.time() - start_time
                if proxy:
                    proxy.record_success(latency)
                
                # Check for CAPTCHA
                html_text = response.text
                if HtmlParser.detect_captcha(html_text):
                    logger.warning("CAPTCHA detected in response! Initiating solver workflow...")
                    
                    # Look for sitekey
                    sitekey = HtmlParser.extract_recaptcha_sitekey(html_text)
                    if not sitekey:
                        # Fallback or general captcha
                        logger.warning("Could not extract Google reCAPTCHA sitekey. Attempting mock solving fallback.")
                        sitekey = "mock_sitekey"
                        
                    solution_token = self.captcha_solver.solve_recaptcha(site_key=sitekey, page_url=url)
                    
                    if solution_token:
                        # Submit solved captcha token - typically done via query parameters or post request
                        # Here, we will append it or execute the verification step.
                        logger.info("Resubmitting request with solved CAPTCHA token...")
                        # Simulate sending captcha token to verification endpoint or adding as parameter
                        resolved_url = f"{url}?g-recaptcha-response={solution_token}"
                        response = self.session.get(resolved_url, headers=headers, proxies=proxies_dict, timeout=self.default_timeout)
                        html_text = response.text
                    else:
                        logger.error("CAPTCHA solving failed or timed out.")
                        if proxy:
                            proxy.record_failure()
                        continue # try another proxy/attempt
                
                response.raise_for_status()
                
                # Parsing phase
                if parse_func:
                    return parse_func(html_text)
                elif extraction_rules:
                    parser = HtmlParser()
                    return parser.parse(html_text, extraction_rules)
                else:
                    return {"html": html_text, "status_code": response.status_code}
                    
            except (requests.exceptions.RequestException, requests.exceptions.HTTPError) as e:
                last_exception = e
                logger.error(f"Error on attempt {attempt}: {e}")
                if proxy:
                    proxy.record_failure()
                    # If consecutive failures exceed threshold, it's blacklisted internally by Proxy.is_active flag
                    if not proxy.is_active:
                        logger.warning(f"Proxy {proxy.url} deactivated due to repeated failures.")
                        
                # Back off before attempting with another proxy
                time.sleep(1)
                
        raise Exception(f"Failed to scrape url after {self.max_retries} attempts. Last error: {last_exception}")
