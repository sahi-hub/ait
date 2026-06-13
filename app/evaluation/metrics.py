import numpy as np
from typing import Optional
from scipy.spatial.distance import euclidean
from app.core.logging import get_logger

logger = get_logger(__name__)


def dtw_distance(a: np.ndarray, b: np.ndarray) -> float:
    n, m = a.shape[0], b.shape[0]
    dtw = np.full((n + 1, m + 1), np.inf)
    dtw[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = euclidean(a[i - 1], b[j - 1])
            dtw[i, j] = cost + min(dtw[i - 1, j], dtw[i, j - 1], dtw[i - 1, j - 1])
    return float(dtw[n, m])


class ForecastMetrics:
    @staticmethod
    def mae(predictions: np.ndarray, targets: np.ndarray) -> float:
        return float(np.mean(np.abs(predictions - targets)))

    @staticmethod
    def rmse(predictions: np.ndarray, targets: np.ndarray) -> float:
        return float(np.sqrt(np.mean((predictions - targets) ** 2)))

    @staticmethod
    def mape(predictions: np.ndarray, targets: np.ndarray) -> float:
        mask = targets != 0
        if not mask.any():
            return 0.0
        return float(np.mean(np.abs((targets[mask] - predictions[mask]) / targets[mask])) * 100)

    @staticmethod
    def smape(predictions: np.ndarray, targets: np.ndarray) -> float:
        denominator = (np.abs(predictions) + np.abs(targets)) / 2
        mask = denominator != 0
        if not mask.any():
            return 0.0
        return float(np.mean(np.abs(targets[mask] - predictions[mask]) / denominator[mask]) * 100)

    @staticmethod
    def directional_accuracy(predictions: np.ndarray, targets: np.ndarray) -> float:
        pred_dir = np.sign(np.diff(predictions, axis=-1))
        true_dir = np.sign(np.diff(targets, axis=-1))
        if pred_dir.size == 0 or true_dir.size == 0:
            return 0.0
        return float(np.mean(pred_dir == true_dir) * 100)

    @staticmethod
    def correlation(predictions: np.ndarray, targets: np.ndarray) -> float:
        pred_flat = predictions.flatten()
        target_flat = targets.flatten()
        if np.std(pred_flat) == 0 or np.std(target_flat) == 0:
            return 0.0
        return float(np.corrcoef(pred_flat, target_flat)[0, 1])

    @staticmethod
    def cosine_similarity(predictions: np.ndarray, targets: np.ndarray) -> float:
        p = predictions.flatten()
        t = targets.flatten()
        norm_p = np.linalg.norm(p)
        norm_t = np.linalg.norm(t)
        if norm_p == 0 or norm_t == 0:
            return 0.0
        return float(np.dot(p, t) / (norm_p * norm_t))

    @staticmethod
    def dtw(predictions: np.ndarray, targets: np.ndarray) -> float:
        try:
            return dtw_distance(predictions, targets)
        except Exception as e:
            logger.debug(f"DTW computation failed: {e}")
            return 0.0

    @staticmethod
    def volatility_accuracy(predictions: np.ndarray, targets: np.ndarray) -> dict:
        pred_vol = np.std(np.diff(predictions, axis=-1), axis=-1)
        true_vol = np.std(np.diff(targets, axis=-1), axis=-1)
        vol_mae = float(np.mean(np.abs(pred_vol - true_vol)))
        vol_mape = float(np.mean(
            np.abs((true_vol - pred_vol) / (true_vol + 1e-8)) * 100
        ))
        return {"vol_mae": vol_mae, "vol_mape": vol_mape}

    @staticmethod
    def wick_accuracy(predictions: np.ndarray, targets: np.ndarray) -> dict:
        pred_upper_wick = predictions[:, 1] - np.maximum(predictions[:, 0], predictions[:, 3])
        pred_lower_wick = np.minimum(predictions[:, 0], predictions[:, 3]) - predictions[:, 2]
        true_upper_wick = targets[:, 1] - np.maximum(targets[:, 0], targets[:, 3])
        true_lower_wick = np.minimum(targets[:, 0], targets[:, 3]) - targets[:, 2]
        return {
            "upper_wick_mae": float(np.mean(np.abs(pred_upper_wick - true_upper_wick))),
            "lower_wick_mae": float(np.mean(np.abs(pred_lower_wick - true_lower_wick))),
        }

    @staticmethod
    def structural_similarity(predictions: np.ndarray, targets: np.ndarray) -> dict:
        pred_norm = (predictions - predictions.mean()) / (predictions.std() + 1e-8)
        target_norm = (targets - targets.mean()) / (targets.std() + 1e-8)
        mse_struct = float(np.mean((pred_norm - target_norm) ** 2))
        corr_struct = float(np.corrcoef(pred_norm.flatten(), target_norm.flatten())[0, 1]) \
            if np.std(pred_norm) > 0 and np.std(target_norm) > 0 else 0.0
        return {"structural_mse": mse_struct, "structural_corr": corr_struct}

    @staticmethod
    def confidence_calibration(predictions: np.ndarray, targets: np.ndarray,
                                confidence_scores: np.ndarray) -> dict:
        errors = np.mean(np.abs(predictions - targets), axis=(1, 2))
        n_bins = 10
        if len(confidence_scores) < n_bins:
            return {"ece": 0.0, "n_samples": len(confidence_scores)}
        bin_edges = np.linspace(0, 1, n_bins + 1)
        ece = 0.0
        for i in range(n_bins):
            mask = (confidence_scores >= bin_edges[i]) & (confidence_scores < bin_edges[i + 1])
            if mask.sum() > 0:
                avg_conf = confidence_scores[mask].mean()
                avg_error = errors[mask].mean()
                ece += (mask.sum() / len(confidence_scores)) * abs(avg_conf - (1 - avg_error))
        return {"ece": float(ece), "n_samples": len(confidence_scores)}

    def compute_all(self, predictions: np.ndarray, targets: np.ndarray,
                    confidence: Optional[np.ndarray] = None) -> dict:
        results = {
            "mae": self.mae(predictions, targets),
            "rmse": self.rmse(predictions, targets),
            "mape": self.mape(predictions, targets),
            "smape": self.smape(predictions, targets),
            "directional_accuracy": self.directional_accuracy(predictions, targets),
            "correlation": self.correlation(predictions, targets),
            "cosine_similarity": self.cosine_similarity(predictions, targets),
            "dtw": self.dtw(predictions, targets),
            "samples": int(predictions.shape[0]),
        }
        results.update(self.volatility_accuracy(predictions, targets))
        results.update(self.wick_accuracy(predictions, targets))
        results.update(self.structural_similarity(predictions, targets))
        if confidence is not None:
            results.update(self.confidence_calibration(predictions, targets, confidence))
        return results


def evaluate_predictions(predictions: np.ndarray, targets: np.ndarray,
                         confidence: Optional[np.ndarray] = None) -> dict:
    metrics = ForecastMetrics()
    return metrics.compute_all(predictions, targets, confidence)
