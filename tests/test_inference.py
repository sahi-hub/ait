import pytest
import numpy as np
import torch


class TestKronosModel:
    def test_resolve_device(self):
        from app.inference.model import KronosInferenceModel
        from app.config.settings import RootConfig
        cfg = RootConfig()
        cfg.model.device = "cpu"
        model = KronosInferenceModel(cfg)
        assert model.device == "cpu"
        assert not model.loaded

    def test_config_defaults(self):
        from app.config.settings import RootConfig
        cfg = RootConfig()
        assert cfg.model.hub_id == "NeoQuasar/Kronos-base"
        assert cfg.model.tokenizer_hub_id == "NeoQuasar/Kronos-Tokenizer-base"

    def test_manager_cache_status(self):
        from app.inference.manager import ModelManager
        manager = ModelManager("/tmp/test_kronos_models")
        status = manager.cache_status()
        assert "kronos-base" in status
        assert "kronos-tokenizer-base" in status


class TestKronosTokenizer:
    def test_imports(self):
        from app.models.kronos import KronosTokenizer, Kronos, KronosPredictor
        assert KronosTokenizer is not None
        assert Kronos is not None
        assert KronosPredictor is not None

    def test_wrapper_no_tokenizer(self):
        from app.inference.tokenizer import KronosTokenizerWrapper
        wrapper = KronosTokenizerWrapper()
        with pytest.raises(RuntimeError):
            wrapper.encode(np.random.randn(10, 6))

    def test_calc_time_stamps(self):
        from app.models.kronos import calc_time_stamps
        import pandas as pd
        ts = pd.Series(pd.date_range("2024-01-01", periods=10, freq="5min"))
        result = calc_time_stamps(ts)
        assert list(result.columns) == ['minute', 'hour', 'weekday', 'day', 'month']
        assert len(result) == 10


class TestKronosPredictorInit:
    def test_predictor_raises_no_model(self, monkeypatch):
        from app.models.kronos import KronosPredictor
        with pytest.raises(Exception):
            KronosPredictor(model=None, tokenizer=None)

    def test_sample_from_logits(self):
        from app.models.kronos import sample_from_logits
        logits = torch.randn(1, 10)
        token = sample_from_logits(logits, temperature=1.0, sample_logits=True)
        assert token.shape == (1, 1)

    def test_top_k_top_p_filtering(self):
        from app.models.kronos import top_k_top_p_filtering
        logits = torch.randn(1, 100)
        filtered = top_k_top_p_filtering(logits, top_k=10)
        assert filtered.shape == logits.shape


class TestForecastingEngine:
    @pytest.fixture
    def mock_engine(self, monkeypatch):
        from app.inference.model import KronosInferenceModel
        from app.inference.tokenizer import KronosTokenizerWrapper
        from app.services.forecasting import ForecastingEngine
        from app.services.storage import PredictionStorage

        model = KronosInferenceModel()
        model._loaded = True
        model.device = "cpu"
        model.model = None
        model.tokenizer = None

        tokenizer = KronosTokenizerWrapper()
        tokenizer.load = lambda t, d: None
        tokenizer.tokenizer = None
        tokenizer.device = "cpu"

        storage = PredictionStorage(base_path="/tmp/test_preds_fc")
        return ForecastingEngine(
            inference_model=model,
            tokenizer_wrapper=tokenizer,
            storage=storage,
        )

    def test_no_predictor_yet(self, mock_engine):
        assert mock_engine.predictor is None
