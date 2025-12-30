"""FastAPI middleware for request logging."""
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from typing import Callable, Tuple, Optional
import time
import secrets
from app.db import get_db_connection, hash_ip


def get_or_create_session_id(request: Request) -> Tuple[str, bool]:
    """Get session ID from cookie or create a new one."""
    session_id = request.cookies.get("session_id")
    session_new = False
    
    if not session_id:
        session_id = secrets.token_urlsafe(32)
        session_new = True
    
    return session_id, session_new


def get_client_ip(request: Request) -> str:
    """Get client IP from x-forwarded-for header or request.client.host."""
    # Check x-forwarded-for header first
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        # Take the first IP (split by comma, strip whitespace)
        client_ip = forwarded_for.split(",")[0].strip()
        if client_ip:
            return client_ip
    
    # Fall back to request.client.host
    if request.client:
        return request.client.host
    
    # If none, use "unknown"
    return "unknown"


def normalize_traffic_label(header_value: Optional[str]) -> Optional[str]:
    """Normalize traffic_label header value."""
    if not header_value:
        return None
    
    normalized = header_value.lower()
    if normalized in ("bot", "human"):
        return normalized
    
    return None


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log HTTP requests to database."""
    
    def __init__(self, app: ASGIApp):
        """Initialize the middleware."""
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process each request and log it to the database."""
        # Get client IP (with x-forwarded-for support)
        client_ip = get_client_ip(request)
        
        # Hash IP with salt
        ip_hash = hash_ip(client_ip)
        
        # Get or create session ID
        session_id, session_new = get_or_create_session_id(request)
        
        # Get raw request fields directly
        path = request.url.path
        method = request.method
        
        # Get traffic_label from header and normalize
        traffic_label = normalize_traffic_label(request.headers.get("x-traffic-label"))
        
        # Measure full request handling time
        start_time = time.time()
        
        # Process the request
        response = await call_next(request)
        
        # Calculate response time (full request handling time)
        response_time_ms = int((time.time() - start_time) * 1000)
        
        # Get status code
        status_code = response.status_code
        
        # Store request in database
        # NEVER let DB errors break the request
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO request_logs (
                            path, method, status_code, session_id, session_new,
                            ip_hash, user_agent, referer, response_time_ms, traffic_label
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            path,
                            method,
                            status_code,
                            session_id,
                            session_new,
                            ip_hash,
                            request.headers.get("user-agent"),
                            request.headers.get("referer"),
                            response_time_ms,
                            traffic_label,  # NULL if header missing or invalid
                        )
                    )
        except Exception as e:
            # Log error but NEVER block the request
            print(f"Error storing request (non-blocking): {e}")
        
        # ALWAYS set session cookie if new session (even if DB insert failed)
        if session_new:
            response.set_cookie(
                key="session_id",
                value=session_id,
                httponly=True,
                samesite="lax",
                max_age=86400 * 30  # 30 days
            )
        
        return response
