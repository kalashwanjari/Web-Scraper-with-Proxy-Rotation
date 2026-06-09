# Robust Web Scraper with Proxy Rotation

A resilient, production-grade Python web scraping engine built to rotate through proxies, manage session state, bypass rate-limits and geo-restrictions, solve CAPTCHAs, and extract structured data while remaining stealthy.

## Features

- **Proxy Management**:
  - Automatically fetches free proxies from public sources.
  - Supports custom SOCKS4/SOCKS5/HTTP/HTTPS proxy lists.
  - Tests latency, protocol compatibility, and anonymity.
  - Automatically blacklists non-responsive or failing proxies.
  - Supports multiple rotation strategies (random, round-robin, performance-weighted).

- **Stealth Optimization**:
  - Rotates User-Agents across requests.
  - Synchronizes client hint headers (`Sec-Ch-Ua`, `Sec-Ch-Ua-Platform`, `Sec-Ch-Ua-Mobile`) to match User-Agents, preventing anti-bot fingerprints mismatch.
  - Randomized request delays with jitter to mimic human browsing patterns.

- **Resilience Engineering**:
  - Exponential backoff with jitter on `429` (Rate-limited), `502`, `503`, and `504` errors.
  - Fallback logic to switch proxy and retry requests on connection reset/timeouts.
  - Fully customizable maximum retry bounds.

- **CAPTCHA Bypass Workflow**:
  - Automatically parses HTML to detect standard reCAPTCHA, hCaptcha, Turnstile, and other check patterns.
  - Integrates with 2Captcha and Anti-Captcha APIs.
  - Implements a Mock solving flow for offline development and local test verification.

- **Parsing & Data Extraction**:
  - Parsed data output using BeautifulSoup CSS selectors.
  - Strict mapping validations logging warnings on DOM layout changes.

---

## Directory Structure

```text
├── scraper/
│   ├── __init__.py
│   ├── proxy_manager.py  # Sourcing, validation, and health database
│   ├── stealth.py        # User-Agent list, Client Hints, human jitter delays
│   ├── captcha_solver.py # 2Captcha, Anti-Captcha, and Mock solver clients
│   ├── engine.py         # Request coordinator, session, and retry handlers
│   └── parser.py         # BeautifulSoup parsed schemas and sitekey extractors
├── tests/
│   ├── __init__.py
│   └── test_scraper.py   # Unit testing suite
├── requirements.txt      # External dependencies
├── README.md             # Project documentation
└── main.py               # Main demo execution script
```

---

## Setup & Execution

### 1. Installation

Requires Python 3.8+ (Tested on Python 3.14).

```bash
pip install -r requirements.txt
```

### 2. Running the Demo Script

Run the scraper demo, which fetches, validates public proxies, runs a scrape with headers rotation, extracts data from a benign mock page, and outputs results:

```bash
python main.py
```

### 3. Running Unit Tests

Run the test suite containing checks for all components:

```bash
python -m unittest tests/test_scraper.py
```
