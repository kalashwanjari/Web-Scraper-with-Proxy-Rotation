import random
import time
from typing import Dict, Any

# Curated list of User-Agents and matching client hints / platforms to prevent fingerprint mismatches.
USER_AGENTS_POOL = [
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "platform": '"Windows"',
        "sec_ch_ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
        "mobile": "?0"
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "platform": '"macOS"',
        "sec_ch_ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
        "mobile": "?0"
    },
    {
        "user_agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "platform": '"Linux"',
        "sec_ch_ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
        "mobile": "?0"
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "platform": '"Windows"',
        "sec_ch_ua": None,  # Firefox doesn't typically send Sec-CH-UA headers by default in the same way
        "mobile": "?0"
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
        "platform": '"macOS"',
        "sec_ch_ua": None,  # Safari doesn't support client hints
        "mobile": "?0"
    },
    {
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Mobile/15E148 Safari/604.1",
        "platform": '"iOS"',
        "sec_ch_ua": None,
        "mobile": "?1"
    },
    {
        "user_agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
        "platform": '"Android"',
        "sec_ch_ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
        "mobile": "?1"
    }
]

ACCEPT_LANGUAGES = [
    "en-US,en;q=0.9",
    "en-GB,en;q=0.8,en-US;q=0.6,en;q=0.4",
    "en-US,en;q=0.9,es;q=0.8,fr;q=0.7",
    "en-CA,en-US;q=0.9,en;q=0.8"
]

class StealthManager:
    @staticmethod
    def get_random_headers() -> Dict[str, str]:
        """
        Generate realistic request headers with rotated fingerprints.
        """
        ua_info = random.choice(USER_AGENTS_POOL)
        
        headers = {
            "User-Agent": ua_info["user_agent"],
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": random.choice(ACCEPT_LANGUAGES),
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }
        
        # Add Client Hints for browsers/OS that support them
        if ua_info["sec_ch_ua"]:
            headers["Sec-Ch-Ua"] = ua_info["sec_ch_ua"]
        if ua_info["platform"]:
            headers["Sec-Ch-Ua-Platform"] = ua_info["platform"]
        if ua_info["mobile"]:
            headers["Sec-Ch-Ua-Mobile"] = ua_info["mobile"]
            
        return headers

    @staticmethod
    def wait_human_delay(min_delay: float = 1.0, max_delay: float = 4.0):
        """
        Mimic human browsing patterns by waiting a randomized interval with jitter.
        """
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)
        return delay
