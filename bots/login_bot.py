"""Login attempt bot for testing."""
import requests
import time
import random
from typing import Dict


def login_bot(base_url: str = "http://localhost:8000", n_requests: int = 10):
    """Simulate a bot attempting to login."""
    print(f"Starting login bot - {n_requests} requests to {base_url}")
    
    # Common login paths
    login_paths = ["/login", "/auth/login", "/api/login", "/signin"]
    
    # Common usernames/passwords bots try
    credentials = [
        {"username": "admin", "password": "admin"},
        {"username": "admin", "password": "password"},
        {"username": "user", "password": "user"},
        {"username": "test", "password": "test"},
    ]
    
    for i in range(n_requests):
        path = random.choice(login_paths)
        url = f"{base_url}{path}"
        
        creds = random.choice(credentials)
        
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        data = {
            "username": creds["username"],
            "password": creds["password"],
        }
        
        try:
            response = requests.post(url, json=data, headers=headers, timeout=5)
            print(f"Request {i+1}/{n_requests}: {path} - Status: {response.status_code}")
        except Exception as e:
            print(f"Request {i+1}/{n_requests}: Error - {e}")
        
        # Random delay
        time.sleep(random.uniform(0.3, 1.5))


if __name__ == "__main__":
    import sys
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    n_requests = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    login_bot(base_url, n_requests)

