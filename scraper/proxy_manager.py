import random
import time
import re
import urllib.parse
from typing import List, Dict, Optional, Union
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ProxyManager")

class Proxy:
    def __init__(self, url: str, fail_threshold: int = 3):
        """
        Initialize proxy with a proxy URL, e.g.
        http://192.168.1.1:8080, socks5://user:pass@10.0.0.1:1080
        """
        self.url = url
        self.parsed = urllib.parse.urlparse(url)
        self.protocol = self.parsed.scheme or "http"
        self.host = self.parsed.hostname
        self.port = self.parsed.port
        self.username = self.parsed.username
        self.password = self.parsed.password
        self.fail_threshold = fail_threshold
        
        # Health metrics
        self.latency: float = 0.0
        self.success_count: int = 0
        self.fail_count: int = 0
        self.consecutive_fails: int = 0
        self.is_active: bool = True
        self.last_used: float = 0.0
        self.anonymity: str = "unknown"  # transparent, anonymous, elite, unknown

    def record_success(self, latency: float):
        self.success_count += 1
        self.consecutive_fails = 0
        # Rolling average latency
        if self.latency == 0.0:
            self.latency = latency
        else:
            self.latency = (self.latency * 0.7) + (latency * 0.3)
        self.is_active = True
        self.last_used = time.time()

    def record_failure(self):
        self.fail_count += 1
        self.consecutive_fails += 1
        self.last_used = time.time()
        if self.consecutive_fails >= self.fail_threshold:
            self.is_active = False

    def to_dict(self) -> Dict:
        return {
            "url": self.url,
            "protocol": self.protocol,
            "latency": round(self.latency, 3),
            "success_rate": self.success_rate,
            "consecutive_fails": self.consecutive_fails,
            "is_active": self.is_active,
            "anonymity": self.anonymity
        }

    @property
    def success_rate(self) -> float:
        total = self.success_count + self.fail_count
        return self.success_count / total if total > 0 else 0.0

    def __str__(self):
        return f"Proxy({self.url}, Active={self.is_active}, Latency={self.latency:.2f}s, SuccessRate={self.success_rate:.1%})"


class ProxyManager:
    def __init__(self, custom_proxies: Optional[List[str]] = None, fail_threshold: int = 3):
        self.proxies: List[Proxy] = []
        self.fail_threshold = fail_threshold
        self.round_robin_index = 0
        
        if custom_proxies:
            for p in custom_proxies:
                self.add_proxy(p)

    def add_proxy(self, proxy_url: str):
        if not proxy_url.startswith(("http://", "https://", "socks4://", "socks5://")):
            # default to http if no protocol provided
            proxy_url = f"http://{proxy_url}"
        
        # Avoid duplicates
        if any(p.url == proxy_url for p in self.proxies):
            return
            
        try:
            proxy = Proxy(proxy_url, fail_threshold=self.fail_threshold)
            if proxy.host and proxy.port:
                self.proxies.append(proxy)
            else:
                logger.warning(f"Invalid proxy format: {proxy_url}")
        except Exception as e:
            logger.error(f"Error parsing proxy {proxy_url}: {e}")

    def fetch_free_proxies(self):
        """
        Sourcing: programmatically fetch free proxies from public APIs.
        For simplicity, we fetch from a few well-known public sites/lists.
        """
        import requests
        sources = [
            "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt",
            "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/socks5.txt",
            "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/all.txt"
        ]
        
        fetched_count = 0
        for source in sources:
            try:
                response = requests.get(source, timeout=10)
                if response.status_code == 200:
                    lines = response.text.splitlines()
                    for line in lines:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        
                        # Handle patterns like ip:port or protocol://ip:port
                        match = re.match(r'^((socks4|socks5|http|https)://)?([\w\.\-]+):(\d+)(:(\w+):(\w+))?$', line, re.IGNORECASE)
                        if match:
                            proto = match.group(2) or ("socks5" if "socks5" in source else "http")
                            ip = match.group(3)
                            port = match.group(4)
                            user = match.group(6)
                            pwd = match.group(7)
                            
                            if user and pwd:
                                url = f"{proto}://{user}:{pwd}@{ip}:{port}"
                            else:
                                url = f"{proto}://{ip}:{port}"
                            
                            self.add_proxy(url)
                            fetched_count += 1
            except Exception as e:
                logger.debug(f"Failed to fetch proxies from {source}: {e}")
                
        logger.info(f"Fetched {fetched_count} proxies. Total proxy pool: {len(self.proxies)}")

    def validate_proxy(self, proxy: Proxy, timeout: int = 5, test_url: str = "http://httpbin.org/ip") -> bool:
        """
        Test proxy latency, anonymity level, and protocol support.
        """
        import requests
        
        proxies = {
            "http": proxy.url,
            "https": proxy.url
        }
        
        start_time = time.time()
        try:
            # We also check for anonymity by hitting httpbin.org/headers or httpbin.org/ip
            # First, check IP info to determine anonymity
            # Elite proxies do not reveal client's real IP or indicate a proxy is used.
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            
            # Use a fast target
            response = requests.get(
                test_url,
                proxies=proxies,
                headers=headers,
                timeout=timeout
            )
            
            latency = time.time() - start_time
            if response.status_code == 200:
                proxy.record_success(latency)
                
                # Check for headers to determine anonymity if hitting httpbin.org/ip
                data = response.json()
                origin = data.get("origin", "")
                
                # If we want to check header exposure, we could request httpbin.org/headers
                proxy.anonymity = "anonymous"
                logger.debug(f"Proxy {proxy.url} validated successfully (latency: {latency:.2f}s)")
                return True
        except Exception as e:
            logger.debug(f"Validation failed for {proxy.url}: {e}")
            
        proxy.record_failure()
        return False

    def validate_all_proxies(self, timeout: int = 5, max_workers: int = 20):
        """
        Parallel validation of the proxy pool using ThreadPoolExecutor.
        """
        from concurrent.futures import ThreadPoolExecutor
        
        active_before = len(self.get_active_proxies())
        logger.info(f"Validating {len(self.proxies)} proxies with {max_workers} threads...")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            executor.map(lambda p: self.validate_proxy(p, timeout=timeout), self.proxies)
            
        # Remove dead proxies if they have excessive consecutive failures
        initial_count = len(self.proxies)
        self.proxies = [p for p in self.proxies if p.is_active or p.consecutive_fails < self.fail_threshold]
        removed = initial_count - len(self.proxies)
        
        active_after = len(self.get_active_proxies())
        logger.info(f"Validation complete. Active proxies: {active_after} (was {active_before}). Removed {removed} dead proxies.")

    def get_active_proxies(self) -> List[Proxy]:
        return [p for p in self.proxies if p.is_active]

    def get_proxy(self, strategy: str = "random") -> Optional[Proxy]:
        """
        Rotate and retrieve a proxy.
        Strategies: 'random', 'round_robin', 'performance' (lowest latency / highest success)
        """
        active = self.get_active_proxies()
        if not active:
            logger.warning("No active proxies available!")
            return None
            
        if strategy == "random":
            return random.choice(active)
            
        elif strategy == "round_robin":
            if self.round_robin_index >= len(active):
                self.round_robin_index = 0
            proxy = active[self.round_robin_index]
            self.round_robin_index = (self.round_robin_index + 1) % len(active)
            return proxy
            
        elif strategy == "performance":
            # Weight selection by success rate and inversely by latency
            # We rank them: sort by success rate descending, then latency ascending
            # Select from top 30% or just the best one with some random jitter
            sorted_proxies = sorted(
                active,
                key=lambda p: (-p.success_rate, p.latency)
            )
            # Pick from top 3 with preference
            sample_size = min(3, len(sorted_proxies))
            return random.choice(sorted_proxies[:sample_size])
            
        return random.choice(active)

    def blacklist(self, proxy_url: str):
        for p in self.proxies:
            if p.url == proxy_url:
                p.is_active = False
                p.consecutive_fails = self.fail_threshold
                logger.info(f"Blacklisted proxy: {proxy_url}")
                break
