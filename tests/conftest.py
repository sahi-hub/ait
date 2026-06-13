import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta


@pytest.fixture
def sample_ohlcv():
    n = 1000
    base = datetime(2024, 1, 1)
    timestamps = [base + timedelta(minutes=5 * i) for i in range(n)]
    np.random.seed(42)
    prices = 2000 + np.cumsum(np.random.randn(n) * 0.5)
    return pd.DataFrame({
        "timestamp": timestamps,
        "open": prices,
        "high": prices + abs(np.random.randn(n) * 2),
        "low": prices - abs(np.random.randn(n) * 2),
        "close": prices + np.random.randn(n) * 0.5,
        "volume": np.random.randint(100, 10000, n),
    })


@pytest.fixture
def sample_ohlcv_csv(tmp_path, sample_ohlcv):
    path = tmp_path / "xauusd_5m.csv"
    sample_ohlcv.to_csv(path, index=False)
    return path


@pytest.fixture
def sample_processed_df(sample_ohlcv):
    from app.data.features import FeatureEngineer
    fe = FeatureEngineer()
    return fe.transform(sample_ohlcv)


@pytest.fixture
def data_pipeline(tmp_path):
    from app.data.pipeline import DataPipeline
    from app.config.settings import RootConfig
    cfg = RootConfig()
    cfg.data.raw_path = str(tmp_path)
    cfg.data.processed_path = str(tmp_path / "processed")
    cfg.data.context_length = 64
    cfg.data.prediction_horizon = 4
    return DataPipeline(cfg)


@pytest.fixture
def sequence_generator():
    from app.data.sequences import SequenceGenerator
    return SequenceGenerator(context_length=64, prediction_horizon=4, normalize=True)
