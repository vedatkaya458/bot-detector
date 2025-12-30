-- Bot Detector Database Schema
-- Stores raw request logs and aggregated window features

-- Request logs table: stores raw HTTP request data
CREATE TABLE IF NOT EXISTS request_logs (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    path TEXT NOT NULL,
    method TEXT NOT NULL,
    status_code INT NOT NULL,
    session_id TEXT NOT NULL,
    session_new BOOLEAN NOT NULL DEFAULT FALSE,
    ip_hash TEXT NOT NULL,
    user_agent TEXT,
    referer TEXT,
    response_time_ms INT NOT NULL,
    traffic_label TEXT NULL  -- training only: 'bot' or 'human'
);

-- Indexes for request_logs
CREATE INDEX IF NOT EXISTS idx_request_logs_ts ON request_logs (ts);
CREATE INDEX IF NOT EXISTS idx_request_logs_session_ts ON request_logs (session_id, ts);
CREATE INDEX IF NOT EXISTS idx_request_logs_ip_ts ON request_logs (ip_hash, ts);

-- Window features table: stores aggregated features over time windows
CREATE TABLE IF NOT EXISTS window_features (
    id BIGSERIAL PRIMARY KEY,
    window_start TIMESTAMPTZ NOT NULL,
    window_seconds INT NOT NULL,
    session_id TEXT NOT NULL,
    ip_hash TEXT NOT NULL,
    req_count INT NOT NULL,
    unique_paths INT NOT NULL,
    top_path_fraction DOUBLE PRECISION NOT NULL,
    mean_interarrival DOUBLE PRECISION NULL,
    std_interarrival DOUBLE PRECISION NULL,
    burstiness DOUBLE PRECISION NULL,
    status_4xx_rate DOUBLE PRECISION NOT NULL,
    login_fail_count INT NOT NULL,
    ua_changes INT NOT NULL,
    cookie_missing_count INT NOT NULL,
    label INT NULL  -- 1 bot, 0 human, NULL unknown
);

-- Unique constraint for window_features
CREATE UNIQUE INDEX IF NOT EXISTS idx_window_features_unique 
    ON window_features (window_start, window_seconds, session_id);

-- Indexes for window_features
CREATE INDEX IF NOT EXISTS idx_window_features_window_start ON window_features (window_start);
CREATE INDEX IF NOT EXISTS idx_window_features_session_start ON window_features (session_id, window_start);
