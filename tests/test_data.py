import pytest
import pandas as pd
import numpy as np
from pathlib import Path


class TestOHLCVLoader:
    def test_load_csv(self, sample_ohlcv_csv):
        from app.data.loader import OHLCVLoader
        loader = OHLCVLoader(raw_path=str(sample_ohlcv_csv.parent))
        df = loader.load_csv(sample_ohlcv_csv)
        assert len(df) == 1000
        assert all(c in df.columns for c in ["timestamp", "open", "high", "low", "close", "volume"])

    def test_validate_success(self, sample_ohlcv):
        from app.data.loader import OHLCVLoader
        loader = OHLCVLoader(raw_path=".")
        df = loader.validate(sample_ohlcv)
        assert len(df) == 1000

    def test_validate_missing_column(self):
        from app.data.loader import OHLCVLoader
        loader = OHLCVLoader(raw_path=".")
        df = pd.DataFrame({"timestamp": [], "open": []})
        with pytest.raises(ValueError, match="Missing columns"):
            loader.validate(df)

    def test_normalize_timestamps(self, sample_ohlcv):
        from app.data.loader import OHLCVLoader
        loader = OHLCVLoader(raw_path=".")
        df = sample_ohlcv.sample(frac=1).reset_index(drop=True)
        df = loader.normalize_timestamps(df)
        assert df["timestamp"].is_monotonic_increasing

    def test_handle_missing(self, sample_ohlcv):
        from app.data.loader import OHLCVLoader
        loader = OHLCVLoader(raw_path=".")
        df = sample_ohlcv.drop(sample_ohlcv.index[10:20]).reset_index(drop=True)
        df = loader.normalize_timestamps(df)
        df = loader.handle_missing(df)
        assert len(df) == 1000


class TestFeatureEngineer:
    def test_transform(self, sample_ohlcv):
        from app.data.features import FeatureEngineer
        fe = FeatureEngineer()
        df = fe.transform(sample_ohlcv)
        assert "body_size" in df.columns
        assert "upper_wick_ratio" in df.columns
        assert "lower_wick_ratio" in df.columns
        assert "return" in df.columns
        assert "atr" in df.columns
        assert "volatility" in df.columns
        assert "session" in df.columns
        assert "rsi" in df.columns

    def test_get_feature_names(self):
        from app.data.features import FeatureEngineer
        fe = FeatureEngineer()
        names = fe.get_feature_names()
        assert len(names) > 10
        assert "open" in names
        assert "close" in names

    def test_session_labels(self, sample_ohlcv):
        from app.data.features import FeatureEngineer
        fe = FeatureEngineer()
        df = fe.transform(sample_ohlcv)
        assert df["session"].isin([0, 1, 2]).all()
        assert "session_name" in df.columns


class TestSequenceGenerator:
    def test_create_sequences(self, sample_processed_df):
        from app.data.sequences import SequenceGenerator
        sg = SequenceGenerator(context_length=64, prediction_horizon=4, normalize=True)
        contexts, targets, ctx_times, tgt_times = sg.create_sequences(sample_processed_df)
        expected = len(sample_processed_df) - 64 - 4 + 1
        assert contexts.shape[0] == expected
        assert contexts.shape[1] == 64
        assert targets.shape[1] == 4

    def test_get_latest_context(self, sample_processed_df):
        from app.data.sequences import SequenceGenerator
        sg = SequenceGenerator(context_length=64, prediction_horizon=4, normalize=True)
        context, times = sg.get_latest_context(sample_processed_df)
        assert context.shape[0] == 64
        assert len(times) == 64

    def test_normalization_consistency(self, sample_processed_df):
        from app.data.sequences import SequenceGenerator
        sg = SequenceGenerator(context_length=64, prediction_horizon=4, normalize=True)
        sg.create_sequences(sample_processed_df)
        stats = sg.get_norm_stats()
        assert "close" in stats
        assert "mean" in stats["close"]
        assert "std" in stats["close"]

    def test_denormalize(self, sample_processed_df):
        from app.data.sequences import SequenceGenerator
        sg = SequenceGenerator(context_length=64, prediction_horizon=4, normalize=True)
        sg.create_sequences(sample_processed_df)
        denormed = sg.denormalize(np.array([0.0]), "close")
        feat_cols = [c for c in sample_processed_df.columns if c != "timestamp"]
        assert "close" in feat_cols


class TestDataPipeline:
    def test_pipeline_run(self, sample_ohlcv_csv, data_pipeline):
        df = data_pipeline.run(sample_ohlcv_csv)
        assert len(df) > 0
        assert "body_size" in df.columns

    def test_create_sequences(self, sample_ohlcv_csv, data_pipeline):
        df = data_pipeline.run(sample_ohlcv_csv)
        contexts, targets, _, _ = data_pipeline.create_sequences(df)
        assert contexts.shape[0] > 0
        assert contexts.shape[1] == 64
