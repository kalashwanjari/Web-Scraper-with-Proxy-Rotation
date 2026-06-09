from bs4 import BeautifulSoup
import logging
from typing import Dict, Any, Callable, Optional

logger = logging.getLogger("HtmlParser")

class HtmlParser:
    def __init__(self, parser_type: str = "lxml"):
        self.parser_type = parser_type

    def parse(self, html_content: str, extraction_rules: Dict[str, str]) -> Dict[str, Any]:
        """
        Extract structured data using simple CSS selectors.
        extraction_rules: mapping of field names to CSS selectors, e.g.,
        {"title": "h1", "price": ".price"}
        """
        soup = BeautifulSoup(html_content, self.parser_type)
        results = {}
        
        for field, selector in extraction_rules.items():
            try:
                element = soup.select_one(selector)
                if element:
                    results[field] = element.get_text().strip()
                else:
                    results[field] = None
                    logger.warning(f"Selector '{selector}' for field '{field}' was not found in HTML.")
            except Exception as e:
                logger.error(f"Error parsing field '{field}' with selector '{selector}': {e}")
                results[field] = None
                
        return results

    def custom_parse(self, html_content: str, parse_func: Callable[[BeautifulSoup], Dict[str, Any]]) -> Dict[str, Any]:
        """
        Allow users to define custom extraction logic using a lambda/callback.
        """
        soup = BeautifulSoup(html_content, self.parser_type)
        try:
            return parse_func(soup)
        except Exception as e:
            logger.error(f"Custom parse function raised an exception: {e}")
            return {}
            
    @staticmethod
    def detect_captcha(html_content: str) -> bool:
        """
        Helper method to detect common CAPTCHA patterns in HTML content.
        """
        if not html_content:
            return False
            
        html_lower = html_content.lower()
        
        # Check standard indicators
        captcha_indicators = [
            "g-recaptcha",
            "recaptcha/api",
            "hcaptcha.com",
            "h-captcha",
            "cf-challenge",
            "turnstile",
            "captcha-delivery",
            "distil-captcha",
            "please verify you are human",
            "verify you are a human",
            "robot detection",
            "waf bypass",
            "security check"
        ]
        
        return any(indicator in html_lower for indicator in captcha_indicators)

    @staticmethod
    def extract_recaptcha_sitekey(html_content: str) -> Optional[str]:
        """
        Attempts to find a Google reCAPTCHA sitekey in HTML content.
        """
        import re
        # Look for data-sitekey="sitekey" or sitekey: "sitekey"
        match_data = re.search(r'data-sitekey=["\']([^"\']+)["\']', html_content)
        if match_data:
            return match_data.group(1)
            
        match_js = re.search(r'sitekey\s*:\s*["\']([^"\']+)["\']', html_content)
        if match_js:
            return match_js.group(1)
            
        return None
