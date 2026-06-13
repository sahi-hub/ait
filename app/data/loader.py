from pathlib import Path
import pandas as pd
import numpy as np
from typing import Optional
from app.utils.helpers import validate_ohlcv
from app.core.logging import get_logger

logger = get_logger(__name__)


class OHLCVLoader:
    def __init__(self, raw_path: str, file_pattern: str = "*.csv"):
        self.raw_path = Path(raw_path)
        self.file_pattern = file_pattern

    def list_files(self) -> list[Path]:
        return sorted(self.raw_path.glob(self.file_pattern))

    def load_csv(self, path: Path) -> pd.DataFrame:
        logger.info(f"Loading CSV: {path}")
        df = pd.read_csv(path)
        df.columns = [c.strip().lower() for c in df.columns]
        return df

    def validate(self, df: pd.DataFrame) -> pd.DataFrame:
        error = validate_ohlcv(df)
        if error:
            logger.error(f"Validation failed: {error}")
            raise ValueError(error)
        logger.info(f"Validation passed: {len(df)} rows")
        return df

    def normalize_timestamps(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
            df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        df = df.drop_duplicates(subset=["timestamp"])
        logger.info(f"Timestamps normalized: {df['timestamp'].min()} to {df['timestamp'].max()}")
        return df

    def handle_missing(self, df: pd.DataFrame, method: str = "ffill") -> pd.DataFrame:
        before = len(df)
        full_range = pd.date_range(
            start=df["timestamp"].min(),
            end=df["timestamp"].max(),
            freq="5min",
        )
        df = df.set_index("timestamp").reindex(full_range)
        df.index.name = "timestamp"

        nan_count = df.isna().sum().sum()
        if nan_count > 0:
            logger.warning(f"Filling {nan_count} missing values using {method}")
            if method == "ffill":
                df = df.ffill()
            elif method == "interpolate":
                df = df.interpolate(method="linear")
            else:
                raise ValueError(f"Unknown fill method: {method}")

        df = df.reset_index()
        after = len(df)
        logger.info(f"Missing candles handled: {before} -> {after} rows")
        return df

    def load_and_prepare(self, path: Optional[Path] = None) -> pd.DataFrame:
        if path is None:
            files = self.list_files()
            if not files:
                raise FileNotFoundError(f"No CSV files found in {self.raw_path}")
            path = files[0]
            logger.info(f"Auto-selected file: {path}")

        df = self.load_csv(path)
        df = self.validate(df)
        df = self.normalize_timestamps(df)
        df = self.handle_missing(df)
        return df


def load_dataset(raw_path: str = "datasets/raw") -> pd.DataFrame:
    loader = OHLCVLoader(raw_path)
    return loader.load_and_prepare()
