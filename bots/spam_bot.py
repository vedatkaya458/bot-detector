"""Spam bot for testing."""
import requests
import time
import random
from typing import List


def spam_bot(base_url: str = "http://localhost:8000", n_requests: int = 20, rate: float = 0.1):
    """Simulate a spam bot making rapid requests."""
    print(f"Starting spam bot - {n_requests} requests to {base_url} (rate: {rate}s)")
    
    paths = ["/", "/api/endpoint", "/contact", "/submit"]
    
    for i in range(n_requests):
        path = random.choice(paths)
        url = f"{base_url}{path}"
        
        # Spam bots often have minimal or missing headers
        headers = {
            "User-Agent": "bot",
        }
        
        # Sometimes POST spam
        if random.random() > 0.5:
            data = {"spam": "content", "message": "buy now!"}
            try:
                response = requests.post(url, json=data, headers=headers, timeout=2)
                print(f"Request {i+1}/{n_requests}: POST {path} - Status: {response.status_code}")
            except Exception as e:
                print(f"Request {i+1}/{n_requests}: Error - {e}")
        else:
            try:
                response = requests.get(url, headers=headers, timeout=2)
                print(f"Request {i+1}/{n_requests}: GET {path} - Status: {response.status_code}")
            except Exception as e:
                print(f"Request {i+1}/{n_requests}: Error - {e}")
        
        # Very short delay (spam bots are fast)
        time.sleep(rate)


if __name__ == "__main__":
    import sys
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    n_requests = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    rate = float(sys.argv[3]) if len(sys.argv) > 3 else 0.1
    spam_bot(base_url, n_requests, rate)

