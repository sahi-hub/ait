import numpy as np
import pandas as pd
from typing import Optional
from app.core.logging import get_logger

logger = get_logger(__name__)


class SequenceGenerator:
    def __init__(
        self,
        context_length: int = 512,
        prediction_horizon: int = 12,
        normalize: bool = True,
    ):
        self.context_length = context_length
        self.prediction_horizon = prediction_horizon
        self.normalize = normalize
        self._norm_stats: dict = {}

    def _normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        self._norm_stats = {}
        for col in numeric_cols:
            mean = df[col].mean()
            std = df[col].std()
            if std == 0:
                std = 1.0
            self._norm_stats[col] = {"mean": float(mean), "std": float(std)}
            df[col] = (df[col] - mean) / std
        return df

    def denormalize(self, values: np.ndarray, col: str) -> np.ndarray:
        if col not in self._norm_stats:
            return values
        stats = self._norm_stats[col]
        return values * stats["std"] + stats["mean"]

    def _numeric_cols(self, df: pd.DataFrame) -> list[str]:
        return [c for c in df.columns if c != "timestamp" and df[c].dtype.kind in ("f", "i")]

    def create_sequences(
        self, df: pd.DataFrame, feature_cols: Optional[list[str]] = None
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if self.normalize:
            df = self._normalize(df)

        if feature_cols is None:
            feature_cols = self._numeric_cols(df)

        data = df[feature_cols].values
        timestamps = df["timestamp"].values

        total_needed = self.context_length + self.prediction_horizon
        num_sequences = len(df) - total_needed + 1

        if num_sequences <= 0:
            raise ValueError(
                f"Data too short: {len(df)} rows, need at least {total_needed} "
                f"(context={self.context_length} + horizon={self.prediction_horizon})"
            )

        contexts = np.zeros((num_sequences, self.context_length, data.shape[1]), dtype=np.float32)
        targets = np.zeros((num_sequences, self.prediction_horizon, data.shape[1]), dtype=np.float32)
        context_times = np.zeros((num_sequences, self.context_length), dtype="datetime64[ns]")
        target_times = np.zeros((num_sequences, self.prediction_horizon), dtype="datetime64[ns]")

        for i in range(num_sequences):
            start = i
            mid = start + self.context_length
            end = mid + self.prediction_horizon

            contexts[i] = data[start:mid]
            targets[i] = data[mid:end]
            context_times[i] = timestamps[start:mid]
            target_times[i] = timestamps[mid:end]

        logger.info(
            f"Created {num_sequences} sequences: "
            f"context={self.context_length}, horizon={self.prediction_horizon}, "
            f"features={data.shape[1]}"
        )
        return contexts, targets, context_times, target_times

    def get_latest_context(
        self, df: pd.DataFrame, feature_cols: Optional[list[str]] = None
    ) -> tuple[np.ndarray, np.ndarray]:
        if self.normalize:
            df = self._normalize(df)

        if feature_cols is None:
            feature_cols = self._numeric_cols(df)

        data = df[feature_cols].values
        timestamps = df["timestamp"].values

        context = data[-self.context_length:]
        context_ts = timestamps[-self.context_length:]

        logger.info(f"Latest context: {len(context)} candles")
        return context, context_ts

    def get_norm_stats(self) -> dict:
        return self._norm_stats
