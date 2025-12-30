"""Create training dataset from window_features."""
import os
import sys
import pandas as pd
from typing import Tuple
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.settings import settings
from app.db import get_db_connection

load_dotenv()


def load_labeled_window_features(min_rows: int = 50) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Load labeled window features from database.
    
    Returns:
        X: DataFrame with feature columns
        y: Series with labels
    """
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            query = """
            SELECT 
                req_count, unique_paths, top_path_fraction, mean_interarrival, std_interarrival,
                burstiness, status_4xx_rate, login_fail_count, ua_changes, cookie_missing_count,
                label
            FROM window_features
            WHERE label IS NOT NULL
            """
            cur.execute(query)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
    
    # Convert to DataFrame
    df = pd.DataFrame(rows, columns=columns)
    
    if len(df) == 0:
        return pd.DataFrame(), pd.Series(dtype=int)
    
    # Select feature columns in exact order
    feature_cols = [
        'req_count', 'unique_paths', 'top_path_fraction', 'mean_interarrival', 'std_interarrival',
        'burstiness', 'status_4xx_rate', 'login_fail_count', 'ua_changes', 'cookie_missing_count'
    ]
    
    X = df[feature_cols].fillna(0)
    y = df['label']
    
    return X, y


def prepare_dataset() -> Tuple[pd.DataFrame, pd.Series]:
    """Prepare dataset for training."""
    min_rows = 50
    
    # Load labeled window features
    X, y = load_labeled_window_features(min_rows=min_rows)
    
    # Check if we have enough data
    if len(X) < min_rows:
        raise ValueError(
            "Not enough labeled window_features. Run bots with X-Traffic-Label bot/human, "
            "run python -m app.features --minutes ... --window-seconds 60, then retry training."
        )
    
    # Check if we have at least 2 classes
    unique_labels = y.unique()
    if len(unique_labels) < 2:
        raise ValueError(
            "Not enough labeled window_features. Run bots with X-Traffic-Label bot/human, "
            "run python -m app.features --minutes ... --window-seconds 60, then retry training."
        )
    
    return X, y


if __name__ == "__main__":
    X, y = prepare_dataset()
    
    # Save dataset
    os.makedirs("data", exist_ok=True)
    X.to_csv("data/window_features_X.csv", index=False)
    y.to_csv("data/window_features_y.csv", index=False)
    
    print(f"Dataset created: {len(X)} samples")
    print(f"Bot samples: {(y == 1).sum()} ({(y == 1).sum() / len(y) * 100:.1f}%)")
    print(f"Human samples: {(y == 0).sum()} ({(y == 0).sum() / len(y) * 100:.1f}%)")
