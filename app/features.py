"""Window-based feature aggregation from request logs."""
import argparse
from typing import Optional
import pandas as pd
import numpy as np
import psycopg
from datetime import datetime, timedelta, timezone
from app.db import get_db_connection
from app.settings import settings


def floor_to_window(ts: pd.Timestamp, window_seconds: int) -> pd.Timestamp:
    """Floor a timestamp to the start of a window (UTC)."""
    # Convert to UTC if not already
    if ts.tz is None:
        ts = ts.tz_localize('UTC')
    elif ts.tz != timezone.utc:
        ts = ts.tz_convert('UTC')
    
    # Calculate seconds since epoch
    epoch = pd.Timestamp('1970-01-01', tz='UTC')
    seconds_since_epoch = int((ts - epoch).total_seconds())
    
    # Floor to window
    floored_seconds = (seconds_since_epoch // window_seconds) * window_seconds
    
    # Convert back to timestamp
    return epoch + pd.Timedelta(seconds=floored_seconds)


def compute_window_features(df: pd.DataFrame, window_seconds: int) -> pd.DataFrame:
    """
    Compute window-based features from request logs.
    
    Input df columns: ts, path, method, status_code, session_id, session_new, 
                      ip_hash, user_agent, traffic_label
    """
    if len(df) == 0:
        return pd.DataFrame()
    
    # Ensure ts is UTC-aware
    if df['ts'].dt.tz is None:
        df = df.copy()
        df['ts'] = df['ts'].dt.tz_localize('UTC')
    elif df['ts'].dt.tz != timezone.utc:
        df = df.copy()
        df['ts'] = df['ts'].dt.tz_convert('UTC')

            # SAFETY: ensure session_new is strictly 0/1 integers
    df = df.copy()
    df['session_new'] = df['session_new'].fillna(0).astype(int)

    
    # Compute window_start for each row
    df = df.copy()
    df['window_start'] = df['ts'].apply(lambda x: floor_to_window(x, window_seconds))
    
    # Sort by ts within each group for interarrival calculations
    df = df.sort_values(['session_id', 'ip_hash', 'window_start', 'ts'])
    
    # Group by (session_id, ip_hash, window_start)
    grouped = df.groupby(['session_id', 'ip_hash', 'window_start'])
    
    # Compute aggregated features
    features_list = []
    
    for (session_id, ip_hash, window_start), group in grouped:
        req_count = len(group)
        
        # unique_paths
        unique_paths = group['path'].nunique()
        
        # top_path_fraction = max(count(path)) / req_count
        path_counts = group['path'].value_counts()
        top_path_fraction = path_counts.iloc[0] / req_count if req_count > 0 else 0.0
        
        # mean_interarrival / std_interarrival from sorted ts deltas in seconds
        # null if < 2 requests
        if len(group) >= 2:
            deltas = group['ts'].diff().dropna()
            deltas_seconds = deltas.dt.total_seconds()
            mean_interarrival = float(deltas_seconds.mean())
            std_val = deltas_seconds.std(ddof=0)
            std_interarrival = float(std_val) if not np.isnan(std_val) else None
        else:
            mean_interarrival = None
            std_interarrival = None
        
        # burstiness = std/mean if std_interarrival is not None and mean > 0 else null
        burstiness = float(std_interarrival / mean_interarrival) if (std_interarrival is not None and mean_interarrival is not None and mean_interarrival > 0) else None
        
        # status_4xx_rate = count(400 <= status_code < 500) / req_count
        status_4xx_count = ((group['status_code'] >= 400) & (group['status_code'] < 500)).sum()
        status_4xx_rate = status_4xx_count / req_count if req_count > 0 else 0.0
        
        # login_fail_count = count(path='/login' and status_code=401)
        login_fail_count = ((group['path'] == '/login') & (group['status_code'] == 401)).sum()
        
        # ua_changes = number of user_agent changes within the window
        # (count transitions after sorting by ts; treat None as '')
        group_sorted = group.sort_values('ts')
        ua_filled = group_sorted['user_agent'].fillna('')
        ua_changes = (ua_filled != ua_filled.shift()).sum() - 1  # -1 because first row is not a change
        ua_changes = max(0, ua_changes)  # Ensure non-negative
        
        # cookie_missing_count = count(session_new == True)
        cookie_missing_count = int(group['session_new'].sum())
        
        # label:
        # - if any traffic_label == 'bot' => 1
        # - elif any traffic_label == 'human' => 0
        # - else NULL
        traffic_labels = group['traffic_label'].dropna()
        if len(traffic_labels) > 0:
            if (traffic_labels == 'bot').any():
                label = 1
            elif (traffic_labels == 'human').any():
                label = 0
            else:
                label = None
        else:
            label = None
        
        # Clamp counts to INT32 range for Postgres safety
        def clamp_int32(x):
            return max(min(int(x), 2_147_483_647), -2_147_483_648)

        features_list.append({
            'window_start': window_start,
            'window_seconds': window_seconds,
            'session_id': session_id,
            'ip_hash': ip_hash,
            'req_count': clamp_int32(req_count),
            'unique_paths': clamp_int32(unique_paths),
            'top_path_fraction': float(top_path_fraction),
            'mean_interarrival': mean_interarrival,
            'std_interarrival': std_interarrival,
            'burstiness': burstiness,
            'status_4xx_rate': float(status_4xx_rate),
            'login_fail_count': clamp_int32(login_fail_count),
            'ua_changes': clamp_int32(ua_changes),
            'cookie_missing_count': clamp_int32(cookie_missing_count),
            'label': label,
        })
    
    return pd.DataFrame(features_list)


def upsert_window_features(conn: psycopg.Connection, features_df: pd.DataFrame, window_seconds: int) -> int:
    """
    Upsert window features into window_features table.
    
    Uses ON CONFLICT to update existing rows.
    """
    if len(features_df) == 0:
        return 0
    
    with conn.cursor() as cur:
        # Prepare data for executemany
        insert_sql = """
        INSERT INTO window_features (
            window_start, window_seconds, session_id, ip_hash,
            req_count, unique_paths, top_path_fraction,
            mean_interarrival, std_interarrival, burstiness,
            status_4xx_rate, login_fail_count, ua_changes,
            cookie_missing_count, label
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (window_start, window_seconds, session_id)
        DO UPDATE SET
            ip_hash = EXCLUDED.ip_hash,
            req_count = EXCLUDED.req_count,
            unique_paths = EXCLUDED.unique_paths,
            top_path_fraction = EXCLUDED.top_path_fraction,
            mean_interarrival = EXCLUDED.mean_interarrival,
            std_interarrival = EXCLUDED.std_interarrival,
            burstiness = EXCLUDED.burstiness,
            status_4xx_rate = EXCLUDED.status_4xx_rate,
            login_fail_count = EXCLUDED.login_fail_count,
            ua_changes = EXCLUDED.ua_changes,
            cookie_missing_count = EXCLUDED.cookie_missing_count,
            label = EXCLUDED.label
        """
        
                # Convert DataFrame to list of tuples (INT32-safe + psycopg-safe)
        def i32(x):
            if x is None:
                return 0
            if isinstance(x, float) and np.isnan(x):
                return 0
            x = int(x)
            if x > 2_147_483_647:
                return 2_147_483_647
            if x < -2_147_483_648:
                return -2_147_483_648
            return x

        def to_py_dt(x):
            return x.to_pydatetime() if hasattr(x, "to_pydatetime") else x

        rows = []
        for _, row in features_df.iterrows():
            rows.append((
                to_py_dt(row["window_start"]),
                i32(row["window_seconds"]),
                str(row["session_id"]),
                str(row["ip_hash"]),
                i32(row["req_count"]),
                i32(row["unique_paths"]),
                float(row["top_path_fraction"]),
                None if pd.isna(row["mean_interarrival"]) else float(row["mean_interarrival"]),
                None if pd.isna(row["std_interarrival"]) else float(row["std_interarrival"]),
                None if pd.isna(row["burstiness"]) else float(row["burstiness"]),
                float(row["status_4xx_rate"]),
                i32(row["login_fail_count"]),
                i32(row["ua_changes"]),
                i32(row["cookie_missing_count"]),
                None if pd.isna(row["label"]) else i32(row["label"]),
            ))

        cur.executemany(insert_sql, rows)
        return len(rows)


def main():
    """CLI entrypoint for computing window features."""
    parser = argparse.ArgumentParser(description='Compute window features from request logs')
    parser.add_argument('--minutes', type=int, required=True,
                        help='Number of minutes of request_logs to process')
    parser.add_argument('--window-seconds', type=int, required=True,
                        help='Window size in seconds')
    
    args = parser.parse_args()
    
    # Calculate cutoff time
    cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=args.minutes)
    
    # Query request_logs for last N minutes
    with get_db_connection() as conn:
        query = """
        SELECT ts, path, method, status_code, session_id, session_new,
               ip_hash, user_agent, traffic_label
        FROM request_logs
        WHERE ts >= %s
        ORDER BY ts
        """
        
        with conn.cursor() as cur:
            cur.execute(query, (cutoff_time,))
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
    
    # Convert to DataFrame
    df = pd.DataFrame(rows, columns=columns)
    
    if len(df) == 0:
        print(f"No request logs found in the last {args.minutes} minutes")
        return
    
    # Ensure ts is parsed as UTC-aware
    df['ts'] = pd.to_datetime(df['ts'], utc=True)
    
    # Compute window features
    features_df = compute_window_features(df, args.window_seconds)
    
    if len(features_df) == 0:
        print("No window features computed")
        return
    
    # Upsert into window_features
    with get_db_connection() as conn:
        count = upsert_window_features(conn, features_df, args.window_seconds)
        print(f"Upserted {count} window features")


if __name__ == "__main__":
    main()
