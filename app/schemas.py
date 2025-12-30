"""Pydantic schemas for request/response validation."""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class RequestFeatures(BaseModel):
    """Features extracted from a request."""
    ip_hash: str
    user_agent: Optional[str] = None
    path: str
    method: str
    content_length: Optional[int] = None
    referer: Optional[str] = None
    accept_language: Optional[str] = None
    timestamp: datetime


class WindowScore(BaseModel):
    """Bot detection score for a window feature."""
    session_id: str
    window_start: datetime
    window_seconds: int
    score: float
    is_bot: bool
    top_reasons: list[str]


class RequestLog(BaseModel):
    """Request log record from database."""
    id: Optional[int] = None
    ts: datetime
    path: str
    method: str
    status_code: int
    session_id: str
    session_new: bool
    ip_hash: str
    user_agent: Optional[str] = None
    referer: Optional[str] = None
    response_time_ms: int
    traffic_label: Optional[str] = None


class WindowFeature(BaseModel):
    """Window feature record from database."""
    id: Optional[int] = None
    window_start: datetime
    window_seconds: int
    session_id: str
    ip_hash: str
    req_count: int
    unique_paths: int
    top_path_fraction: float
    mean_interarrival: Optional[float] = None
    std_interarrival: Optional[float] = None
    burstiness: Optional[float] = None
    status_4xx_rate: float
    login_fail_count: int
    ua_changes: int
    cookie_missing_count: int
    label: Optional[int] = None  # 1 bot, 0 human, NULL unknown
