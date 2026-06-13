from pathlib import Path
import pandas as pd
from app.data.loader import OHLCVLoader
from app.data.features import FeatureEngineer
from app.data.sequences import SequenceGenerator
from app.config.settings import config
from app.core.logging import get_logger

logger = get_logger(__name__)


class DataPipeline:
    def __init__(self, cfg=None):
        cfg = cfg or config
        self.loader = OHLCVLoader(
            raw_path=cfg.data.raw_path,
            file_pattern=cfg.data.file_pattern,
        )
        self.feature_engineer = FeatureEngineer(
            compute_returns=cfg.features.compute_returns,
            compute_atr=cfg.features.compute_atr,
            compute_volatility=cfg.features.compute_volatility,
            compute_wick_ratios=cfg.features.compute_wick_ratios,
            compute_sessions=cfg.features.compute_sessions,
            atr_period=cfg.features.atr_period,
            volatility_window=cfg.features.volatility_window,
        )
        self.sequence_gen = SequenceGenerator(
            context_length=cfg.data.context_length,
            prediction_horizon=cfg.data.prediction_horizon,
            normalize=True,
        )
        self.processed_path = Path(cfg.data.processed_path)
        self.processed_path.mkdir(parents=True, exist_ok=True)

    def run(self, input_path=None) -> pd.DataFrame:
        logger.info("=== Data Pipeline Start ===")

        df = self.loader.load_and_prepare(input_path)
        logger.info(f"Loaded {len(df)} candles")

        df = self.feature_engineer.transform(df)
        logger.info(f"Feature engineering complete: {len(df)} rows")

        self._save_processed(df)
        logger.info(f"Saved processed data to {self.processed_path}")

        logger.info("=== Data Pipeline Complete ===")
        return df

    def create_sequences(self, df: pd.DataFrame) -> tuple:
        feature_cols = self.feature_engineer.get_feature_names()
        return self.sequence_gen.create_sequences(df, feature_cols)

    def get_latest_context(self, df: pd.DataFrame) -> tuple:
        feature_cols = self.feature_engineer.get_feature_names()
        return self.sequence_gen.get_latest_context(df, feature_cols)

    def _save_processed(self, df: pd.DataFrame):
        path = self.processed_path / "xauusd_5m_processed.parquet"
        df.to_parquet(path, index=False)
        logger.info(f"Saved: {path}")
        path_csv = self.processed_path / "xauusd_5m_processed.csv"
        df.to_csv(path_csv, index=False)
        logger.info(f"Saved: {path_csv}")

    def get_norm_stats(self) -> dict:
        return self.sequence_gen.get_norm_stats()


def run_pipeline(input_path=None) -> pd.DataFrame:
    pipeline = DataPipeline()
    return pipeline.run(input_path)
