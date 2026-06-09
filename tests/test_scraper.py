import unittest
from unittest.mock import MagicMock, patch
import requests
import time
from bs4 import BeautifulSoup

from scraper.proxy_manager import ProxyManager, Proxy
from scraper.stealth import StealthManager
from scraper.captcha_solver import CaptchaSolver
from scraper.parser import HtmlParser
from scraper.engine import ScrapingEngine


class TestProxyManager(unittest.TestCase):
    def setUp(self):
        self.manager = ProxyManager(fail_threshold=2)

    def test_add_proxy(self):
        self.manager.add_proxy("http://1.2.3.4:8080")
        self.assertEqual(len(self.manager.proxies), 1)
        self.assertEqual(self.manager.proxies[0].host, "1.2.3.4")
        self.assertEqual(self.manager.proxies[0].port, 8080)
        self.assertEqual(self.manager.proxies[0].protocol, "http")

    def test_duplicate_proxy(self):
        self.manager.add_proxy("http://1.2.3.4:8080")
        self.manager.add_proxy("http://1.2.3.4:8080")
        self.assertEqual(len(self.manager.proxies), 1)

    def test_get_proxy_strategies(self):
        self.manager.add_proxy("http://1.1.1.1:80")
        self.manager.add_proxy("http://2.2.2.2:80")
        
        # Test random strategy
        p = self.manager.get_proxy(strategy="random")
        self.assertIsNotNone(p)
        
        # Test round-robin strategy
        p1 = self.manager.get_proxy(strategy="round_robin")
        p2 = self.manager.get_proxy(strategy="round_robin")
        p3 = self.manager.get_proxy(strategy="round_robin")
        self.assertNotEqual(p1.url, p2.url)
        self.assertEqual(p1.url, p3.url)

    @patch('requests.get')
    def test_validate_proxy_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"origin": "1.2.3.4"}
        mock_get.return_value = mock_response

        self.manager.add_proxy("http://1.2.3.4:80")
        proxy = self.manager.proxies[0]
        
        success = self.manager.validate_proxy(proxy)
        self.assertTrue(success)
        self.assertTrue(proxy.is_active)
        self.assertEqual(proxy.success_count, 1)

    @patch('requests.get')
    def test_validate_proxy_failure(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectTimeout("Timeout")

        self.manager.add_proxy("http://1.2.3.4:80")
        proxy = self.manager.proxies[0]
        
        success = self.manager.validate_proxy(proxy)
        self.assertFalse(success)
        self.assertEqual(proxy.fail_count, 1)

    def test_blacklist_and_removal(self):
        self.manager.add_proxy("http://1.2.3.4:80")
        proxy = self.manager.proxies[0]
        
        # Report failures up to threshold
        proxy.record_failure()
        self.assertTrue(proxy.is_active)
        proxy.record_failure()
        self.assertFalse(proxy.is_active)
        
        active = self.manager.get_active_proxies()
        self.assertEqual(len(active), 0)


class TestStealthManager(unittest.TestCase):
    def test_get_random_headers(self):
        headers = StealthManager.get_random_headers()
        self.assertIn("User-Agent", headers)
        self.assertIn("Accept", headers)
        self.assertIn("Accept-Language", headers)
        
        # Test dynamic alignment of headers
        if "Chrome" in headers["User-Agent"]:
            self.assertIn("Sec-Ch-Ua", headers)
            self.assertIn("Sec-Ch-Ua-Platform", headers)

    def test_wait_human_delay(self):
        start = time.time()
        delay = StealthManager.wait_human_delay(0.1, 0.3)
        elapsed = time.time() - start
        self.assertTrue(0.1 <= delay <= 0.3)
        self.assertTrue(elapsed >= 0.1)


class TestCaptchaSolver(unittest.TestCase):
    def test_mock_solver(self):
        solver = CaptchaSolver(provider="mock")
        token = solver.solve_recaptcha("sitekey", "http://example.com")
        self.assertEqual(token, "mock_captcha_token_passed_validation")

    @patch('requests.post')
    def test_2captcha_submission_failure(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": 0, "request": "ERROR_KEY_DOES_NOT_EXIST"}
        mock_post.return_value = mock_response

        solver = CaptchaSolver(provider="2captcha", api_key="test_key")
        token = solver.solve_recaptcha("sitekey", "http://example.com")
        self.assertIsNone(token)


class TestHtmlParser(unittest.TestCase):
    def setUp(self):
        self.parser = HtmlParser(parser_type="html.parser")

    def test_parse_selectors(self):
        html = "<html><body><h1 class='title'>Product title</h1><span class='price'>$99</span></body></html>"
        rules = {
            "title": "h1.title",
            "price": ".price",
            "missing": ".missing-class"
        }
        res = self.parser.parse(html, rules)
        self.assertEqual(res["title"], "Product title")
        self.assertEqual(res["price"], "$99")
        self.assertIsNone(res["missing"])

    def test_detect_captcha(self):
        recaptcha_html = "<html><body><form><div class='g-recaptcha' data-sitekey='abc'></div></form></body></html>"
        normal_html = "<html><body><h1>Hello World</h1></body></html>"
        
        self.assertTrue(HtmlParser.detect_captcha(recaptcha_html))
        self.assertFalse(HtmlParser.detect_captcha(normal_html))

    def test_extract_recaptcha_sitekey(self):
        html = '<div class="g-recaptcha" data-sitekey="6LeOeOzUAAAAANqdN..."></div>'
        sitekey = HtmlParser.extract_recaptcha_sitekey(html)
        self.assertEqual(sitekey, "6LeOeOzUAAAAANqdN...")


class TestScrapingEngine(unittest.TestCase):
    @patch('scraper.engine.requests.Session.get')
    def test_scrape_successful(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><body><h1>Scraped Page</h1></body></html>"
        mock_get.return_value = mock_response

        engine = ScrapingEngine()
        result = engine.scrape("http://example.com", extraction_rules={"title": "h1"})
        
        self.assertEqual(result["title"], "Scraped Page")

    @patch('scraper.engine.requests.Session.get')
    def test_scrape_with_retry_and_backoff(self, mock_get):
        # First 2 requests fail with 503, third succeeds
        resp_fail = MagicMock()
        resp_fail.status_code = 503
        resp_fail.raise_for_status.side_effect = requests.exceptions.HTTPError("503 Server Error", response=resp_fail)
        
        resp_ok = MagicMock()
        resp_ok.status_code = 200
        resp_ok.text = "Success"

        mock_get.side_effect = [resp_fail, resp_fail, resp_ok]

        proxy_manager = ProxyManager()
        proxy_manager.add_proxy("http://1.1.1.1:80")
        
        # Patch backoff sleep/time to speed up unit test execution
        with patch('time.sleep', return_value=None):
            engine = ScrapingEngine(proxy_manager=proxy_manager, max_retries=5)
            result = engine.scrape("http://example.com")
            
        self.assertEqual(result["status_code"], 200)
        self.assertEqual(result["html"], "Success")
        self.assertEqual(mock_get.call_count, 3)


if __name__ == "__main__":
    unittest.main()
