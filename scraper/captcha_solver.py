import time
import requests
import logging
from typing import Optional, Dict

logger = logging.getLogger("CaptchaSolver")

class CaptchaSolver:
    def __init__(self, provider: str = "mock", api_key: Optional[str] = None):
        """
        provider: "2captcha", "anti-captcha", or "mock"
        """
        self.provider = provider.lower()
        self.api_key = api_key
        self.cost_accumulated = 0.0

        if self.provider in ["2captcha", "anti-captcha"] and not api_key:
            logger.warning(f"API key missing for provider '{provider}'. Operating in fallback mock mode.")
            self.provider = "mock"

    def solve_recaptcha(self, site_key: str, page_url: str, timeout: int = 120, poll_interval: int = 5) -> Optional[str]:
        """
        Submits and retrieves solution for Google reCAPTCHA v2/v3.
        """
        if self.provider == "mock":
            logger.info("Mock CAPTCHA solver invoked.")
            time.sleep(1)
            return "mock_captcha_token_passed_validation"
            
        elif self.provider == "2captcha":
            return self._solve_2captcha(site_key, page_url, timeout, poll_interval)
            
        elif self.provider == "anti-captcha":
            return self._solve_anticaptcha(site_key, page_url, timeout, poll_interval)
            
        return None

    def _solve_2captcha(self, site_key: str, page_url: str, timeout: int, poll_interval: int) -> Optional[str]:
        in_url = "http://2captcha.com/in.php"
        res_url = "http://2captcha.com/res.php"
        
        payload = {
            "key": self.api_key,
            "method": "userrecaptcha",
            "googlekey": site_key,
            "pageurl": page_url,
            "json": 1
        }
        
        try:
            # Step 1: Submit CAPTCHA
            logger.info("Submitting reCAPTCHA to 2Captcha...")
            resp = requests.post(in_url, data=payload, timeout=15)
            resp_data = resp.json()
            
            if resp_data.get("status") != 1:
                logger.error(f"2Captcha submission failed: {resp_data.get('request')}")
                return None
                
            request_id = resp_data.get("request")
            logger.info(f"reCAPTCHA submitted. Request ID: {request_id}. Polling for solution...")
            
            # Step 2: Poll for solution
            start_time = time.time()
            while time.time() - start_time < timeout:
                time.sleep(poll_interval)
                poll_resp = requests.get(
                    res_url,
                    params={
                        "key": self.api_key,
                        "action": "get",
                        "id": request_id,
                        "json": 1
                    },
                    timeout=15
                )
                poll_data = poll_resp.json()
                
                if poll_data.get("status") == 1:
                    token = poll_data.get("request")
                    # Track API costs (roughly $0.0029 per reCAPTCHA solve for 2Captcha)
                    self.cost_accumulated += 0.00299
                    logger.info("CAPTCHA successfully solved by 2Captcha!")
                    return token
                    
                if poll_data.get("request") == "CAPCHA_NOT_READY":
                    logger.debug("CAPTCHA not ready yet, retrying...")
                    continue
                    
                logger.error(f"2Captcha polling error: {poll_data.get('request')}")
                return None
                
            logger.error("2Captcha solving timed out.")
        except Exception as e:
            logger.error(f"Exception during 2Captcha invocation: {e}")
        return None

    def _solve_anticaptcha(self, site_key: str, page_url: str, timeout: int, poll_interval: int) -> Optional[str]:
        create_task_url = "https://api.anti-captcha.com/createTask"
        get_result_url = "https://api.anti-captcha.com/getTaskResult"
        
        task_payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "NoCaptchaTaskProxyless",
                "websiteURL": page_url,
                "websiteKey": site_key
            }
        }
        
        try:
            logger.info("Submitting reCAPTCHA to Anti-Captcha...")
            resp = requests.post(create_task_url, json=task_payload, timeout=15)
            resp_data = resp.json()
            
            if resp_data.get("errorId", 1) != 0:
                logger.error(f"Anti-Captcha submission failed: {resp_data.get('errorDescription')}")
                return None
                
            task_id = resp_data.get("taskId")
            logger.info(f"reCAPTCHA submitted. Task ID: {task_id}. Polling for solution...")
            
            start_time = time.time()
            result_payload = {
                "clientKey": self.api_key,
                "taskId": task_id
            }
            
            while time.time() - start_time < timeout:
                time.sleep(poll_interval)
                poll_resp = requests.post(get_result_url, json=result_payload, timeout=15)
                poll_data = poll_resp.json()
                
                if poll_data.get("errorId", 1) != 0:
                    logger.error(f"Anti-Captcha polling error: {poll_data.get('errorDescription')}")
                    return None
                    
                status = poll_data.get("status")
                if status == "ready":
                    solution = poll_data.get("solution", {}).get("gRecaptchaResponse")
                    self.cost_accumulated += 0.002
                    logger.info("CAPTCHA successfully solved by Anti-Captcha!")
                    return solution
                    
                logger.debug("CAPTCHA not ready yet, retrying...")
                
            logger.error("Anti-Captcha solving timed out.")
        except Exception as e:
            logger.error(f"Exception during Anti-Captcha invocation: {e}")
        return None

    def get_accumulated_cost(self) -> float:
        return self.cost_accumulated
