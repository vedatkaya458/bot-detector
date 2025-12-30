"""FastAPI application main entry point."""
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
from typing import List, Optional
import pandas as pd
import psycopg
from app.middleware import RequestLoggingMiddleware
from app.db import init_db, get_db_connection
from app.schemas import RequestLog, WindowScore, WindowFeature
from app.scorer import scorer
from app.settings import settings
from app.features import floor_to_window


app = FastAPI(
    title="Bot Detector",
    description="API for detecting bot traffic",
    version="1.0.0"
)

# Add request logging middleware
app.add_middleware(RequestLoggingMiddleware)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    try:
        init_db()
        print("Database initialized successfully")
    except Exception as e:
        print(f"Warning: Could not initialize database: {e}")


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Bot Detector API", "version": "1.0.0"}


@app.get("/health")
async def health():
    """Health check endpoint."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}


@app.get("/score", response_model=WindowScore)
async def score_window(
    session_id: str,
    window_start: Optional[datetime] = None,
    window_seconds: int = 60
):
    """
    Score a window feature for bot probability.
    
    If window_start is not provided, uses the latest window for the session_id.
    If window_start is provided, it will be normalized to the window boundary.
    """
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if window_start:
                # Normalize window_start to window boundary
                ts = pd.to_datetime(window_start, utc=True)
                floored_start = floor_to_window(ts, window_seconds)
                # Convert back to datetime for SQL query
                floored_datetime = floored_start.to_pydatetime()
                
                cur.execute(
                    """
                    SELECT window_start, window_seconds, session_id, ip_hash,
                           req_count, unique_paths, top_path_fraction, mean_interarrival,
                           std_interarrival, burstiness, status_4xx_rate, login_fail_count,
                           ua_changes, cookie_missing_count, label
                    FROM window_features
                    WHERE session_id = %s AND window_start = %s AND window_seconds = %s
                    LIMIT 1
                    """,
                    (session_id, floored_datetime, window_seconds)
                )
            else:
                # Get latest window for session_id
                if window_seconds:
                    cur.execute(
                        """
                        SELECT window_start, window_seconds, session_id, ip_hash,
                               req_count, unique_paths, top_path_fraction, mean_interarrival,
                               std_interarrival, burstiness, status_4xx_rate, login_fail_count,
                               ua_changes, cookie_missing_count, label
                        FROM window_features
                        WHERE session_id = %s AND window_seconds = %s
                        ORDER BY window_start DESC
                        LIMIT 1
                        """,
                        (session_id, window_seconds)
                    )
                else:
                    cur.execute(
                        """
                        SELECT window_start, window_seconds, session_id, ip_hash,
                               req_count, unique_paths, top_path_fraction, mean_interarrival,
                               std_interarrival, burstiness, status_4xx_rate, login_fail_count,
                               ua_changes, cookie_missing_count, label
                        FROM window_features
                        WHERE session_id = %s
                        ORDER BY window_start DESC
                        LIMIT 1
                        """,
                        (session_id,)
                    )
            
            row = cur.fetchone()
            if not row:
                raise HTTPException(
                    status_code=404,
                    detail=f"No window features found for session_id={session_id}"
                )
            
            # Build window_row dictionary
            window_row = {
                "window_start": row[0],
                "window_seconds": row[1],
                "session_id": row[2],
                "ip_hash": row[3],
                "req_count": row[4],
                "unique_paths": row[5],
                "top_path_fraction": float(row[6]),
                "mean_interarrival": float(row[7]) if row[7] is not None else None,
                "std_interarrival": float(row[8]) if row[8] is not None else None,
                "burstiness": float(row[9]) if row[9] is not None else None,
                "status_4xx_rate": float(row[10]),
                "login_fail_count": row[11],
                "ua_changes": row[12],
                "cookie_missing_count": row[13],
                "label": row[14],
            }
    
    # Score the window
    bot_score = scorer.score_window(window_row)
    is_bot = bot_score >= 0.5
    top_reasons = scorer.top_reasons_window(window_row, k=3)
    
    return WindowScore(
        session_id=session_id,
        window_start=window_row["window_start"],
        window_seconds=window_row["window_seconds"],
        score=bot_score,
        is_bot=is_bot,
        top_reasons=top_reasons
    )


@app.get("/logs", response_model=List[RequestLog])
async def get_logs(limit: int = 100, session_id: Optional[str] = None):
    """Get recent request logs, optionally filtered by session_id."""
    # Clamp limit to 1..500
    limit = max(1, min(500, limit))
    
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if session_id:
                cur.execute(
                    """
                    SELECT id, ts, path, method, status_code, session_id, session_new,
                           ip_hash, user_agent, referer, response_time_ms, traffic_label
                    FROM request_logs
                    WHERE session_id = %s
                    ORDER BY ts DESC
                    LIMIT %s
                    """,
                    (session_id, limit)
                )
            else:
                cur.execute(
                    """
                    SELECT id, ts, path, method, status_code, session_id, session_new,
                           ip_hash, user_agent, referer, response_time_ms, traffic_label
                    FROM request_logs
                    ORDER BY ts DESC
                    LIMIT %s
                    """,
                    (limit,)
                )
            
            rows = cur.fetchall()
            return [
                RequestLog(
                    id=row[0],
                    ts=row[1],
                    path=row[2],
                    method=row[3],
                    status_code=row[4],
                    session_id=row[5],
                    session_new=bool(row[6]),
                    ip_hash=row[7],
                    user_agent=row[8],
                    referer=row[9],
                    response_time_ms=row[10],
                    traffic_label=row[11]
                )
                for row in rows
            ]


@app.get("/window-features", response_model=List[WindowFeature])
async def get_window_features(
    limit: int = 100,
    session_id: Optional[str] = None,
    window_seconds: Optional[int] = None
):
    """Get window features, optionally filtered by session_id or window_seconds."""
    # Clamp limit to 1..500
    limit = max(1, min(500, limit))
    
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            conditions = []
            params = []
            
            if session_id:
                conditions.append("session_id = %s")
                params.append(session_id)
            
            if window_seconds:
                conditions.append("window_seconds = %s")
                params.append(window_seconds)
            
            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            params.append(limit)
            
            query = f"""
                SELECT id, window_start, window_seconds, session_id, ip_hash,
                       req_count, unique_paths, top_path_fraction, mean_interarrival,
                       std_interarrival, burstiness, status_4xx_rate, login_fail_count,
                       ua_changes, cookie_missing_count, label
                FROM window_features
                {where_clause}
                ORDER BY window_start DESC
                LIMIT %s
            """
            
            cur.execute(query, params)
            rows = cur.fetchall()
            return [
                WindowFeature(
                    id=row[0],
                    window_start=row[1],
                    window_seconds=row[2],
                    session_id=row[3],
                    ip_hash=row[4],
                    req_count=row[5],
                    unique_paths=row[6],
                    top_path_fraction=float(row[7]),
                    mean_interarrival=float(row[8]) if row[8] is not None else None,
                    std_interarrival=float(row[9]) if row[9] is not None else None,
                    burstiness=float(row[10]) if row[10] is not None else None,
                    status_4xx_rate=float(row[11]),
                    login_fail_count=row[12],
                    ua_changes=row[13],
                    cookie_missing_count=row[14],
                    label=row[15]
                )
                for row in rows
            ]


@app.get("/stats")
async def get_stats():
    """Get statistics about request logs."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # Total requests
            cur.execute("SELECT COUNT(*) FROM request_logs")
            total = cur.fetchone()[0]
            
            # Unique sessions
            cur.execute("SELECT COUNT(DISTINCT session_id) FROM request_logs")
            unique_sessions = cur.fetchone()[0]
            
            # Average response time
            cur.execute("SELECT AVG(response_time_ms) FROM request_logs")
            avg_response_time = cur.fetchone()[0] or 0.0
            
            # 4xx errors
            cur.execute("SELECT COUNT(*) FROM request_logs WHERE status_code >= 400 AND status_code < 500")
            errors_4xx = cur.fetchone()[0]
            
            # Window features count
            cur.execute("SELECT COUNT(*) FROM window_features")
            window_count = cur.fetchone()[0]
            
            return {
                "total_requests": total,
                "unique_sessions": unique_sessions,
                "average_response_time_ms": float(avg_response_time),
                "4xx_errors": errors_4xx,
                "error_rate": (errors_4xx / total * 100) if total > 0 else 0.0,
                "window_features_count": window_count
            }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
