"""Bot detection scoring using trained model for window features."""
import os
import joblib
import numpy as np
from typing import Dict, Optional, Any
from pathlib import Path

# Feature columns in exact order matching training
FEATURE_COLUMNS = [
    "req_count",
    "unique_paths",
    "top_path_fraction",
    "mean_interarrival",
    "std_interarrival",
    "burstiness",
    "status_4xx_rate",
    "login_fail_count",
    "ua_changes",
    "cookie_missing_count",
]


class BotScorer:
    """Bot detection scorer using a trained model for window features."""
    
    def __init__(self, model_path: Optional[str] = None):
        """Initialize the scorer with a trained model."""
        if model_path is None:
            # Try app/model.joblib first, fall back to models/bot_detector_model.joblib
            app_model_path = Path(__file__).parent / "model.joblib"
            if app_model_path.exists():
                model_path = str(app_model_path)
            else:
                model_path = os.path.join("models", "bot_detector_model.joblib")
        
        self.model_path = model_path
        self.model: Optional[object] = None
        self._model_loaded = False
    
    def _load_model(self) -> None:
        """Lazy-load the trained model from disk."""
        if self._model_loaded:
            return
        
        if os.path.exists(self.model_path):
            try:
                self.model = joblib.load(self.model_path)
            except Exception as e:
                print(f"Error loading model from {self.model_path}: {e}")
                self.model = None
        else:
            self.model = None
        
        self._model_loaded = True
    
    def score_window(self, window_row: Dict[str, Any]) -> float:
        """
        Score a window feature row and return bot probability (0-1).
        
        Args:
            window_row: Dictionary with window feature columns
            
        Returns:
            Bot probability (0-1), or 0.5 if model missing
        """
        self._load_model()
        
        if self.model is None:
            return 0.5
        
        try:
            # Build feature vector in FEATURE_COLUMNS order, fill missing/None/NaN with 0
            feature_vector = []
            for col in FEATURE_COLUMNS:
                value = window_row.get(col)
                if value is None or (isinstance(value, float) and np.isnan(value)):
                    value = 0.0
                feature_vector.append(float(value))
            
            # Convert to 2D numpy array
            feature_array = np.array([feature_vector])
            
            # Get probability of being a bot (class 1)
            if hasattr(self.model, "predict_proba"):
                proba = self.model.predict_proba(feature_array)[0]
                # Assuming class 1 is bot
                return float(proba[1] if len(proba) > 1 else proba[0])
            else:
                # If model doesn't have predict_proba, use decision function
                score = self.model.decision_function(feature_array)[0]
                # Normalize to 0-1 range (sigmoid-like)
                return float(1 / (1 + np.exp(-score)))
        except Exception as e:
            # Return default score on error
            print(f"Error scoring window features: {e}")
            return 0.5
    
    def top_reasons_window(self, window_row: Dict[str, Any], k: int = 3) -> list[str]:
        """
        Get top-k feature reasons for the bot score.
        
        For RandomForest: uses feature_importances_ * abs(value) as approximate contribution.
        
        Args:
            window_row: Dictionary with window feature columns
            k: Number of top reasons to return
            
        Returns:
            List of top-k feature names, or empty list if not available
        """
        self._load_model()
        
        if self.model is None or not hasattr(self.model, "feature_importances_"):
            return []
        
        try:
            # Build feature vector and compute contributions
            contributions = []
            for col in FEATURE_COLUMNS:
                value = window_row.get(col)
                if value is None or (isinstance(value, float) and np.isnan(value)):
                    value = 0.0
                else:
                    value = float(value)
                
                # Get feature importance (find index of this column)
                col_idx = FEATURE_COLUMNS.index(col)
                importance = self.model.feature_importances_[col_idx]
                
                # Contribution = importance * abs(value)
                contribution = importance * abs(value)
                contributions.append((col, contribution))
            
            # Sort by contribution (descending) and return top-k feature names
            contributions.sort(key=lambda x: x[1], reverse=True)
            return [col for col, _ in contributions[:k]]
        except Exception as e:
            print(f"Error computing top reasons: {e}")
            return []


# Global scorer instance
scorer = BotScorer()
