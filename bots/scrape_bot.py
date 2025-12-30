"""Simple web scraping bot for testing."""
import requests
import time
import random
from typing import List


def scrape_bot(base_url: str = "http://localhost:8000", n_requests: int = 10):
    """Simulate a scraping bot making requests."""
    print(f"Starting scrape bot - {n_requests} requests to {base_url}")
    
    paths = ["/", "/health", "/stats", "/requests"]
    
    for i in range(n_requests):
        path = random.choice(paths)
        url = f"{base_url}{path}"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; ScrapeBot/1.0; +http://example.com/bot)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        
        try:
            response = requests.get(url, headers=headers, timeout=5)
            print(f"Request {i+1}/{n_requests}: {path} - Status: {response.status_code}")
        except Exception as e:
            print(f"Request {i+1}/{n_requests}: Error - {e}")
        
        # Random delay between requests
        time.sleep(random.uniform(0.5, 2.0))


if __name__ == "__main__":
    import sys
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    n_requests = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    scrape_bot(base_url, n_requests)

