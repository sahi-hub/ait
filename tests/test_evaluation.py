import pytest
import numpy as np


class TestForecastMetrics:
    @pytest.fixture
    def metrics(self):
        from app.evaluation.metrics import ForecastMetrics
        return ForecastMetrics()

    def test_mae_perfect(self, metrics):
        pred = np.array([[1.0, 2.0], [3.0, 4.0]])
        target = np.array([[1.0, 2.0], [3.0, 4.0]])
        assert metrics.mae(pred, target) == 0.0

    def test_rmse(self, metrics):
        pred = np.array([[2.0, 2.0]])
        target = np.array([[0.0, 0.0]])
        assert metrics.rmse(pred, target) == 2.0

    def test_mape(self, metrics):
        pred = np.array([[110.0, 220.0]])
        target = np.array([[100.0, 200.0]])
        assert metrics.mape(pred, target) == 10.0

    def test_directional_accuracy(self, metrics):
        pred = np.array([[1.0, 2.0, 3.0]])
        target = np.array([[1.0, 2.0, 3.0]])
        assert metrics.directional_accuracy(pred, target) == 100.0

    def test_cosine_similarity(self, metrics):
        pred = np.array([[1.0, 2.0]])
        target = np.array([[1.0, 2.0]])
        assert abs(metrics.cosine_similarity(pred, target) - 1.0) < 1e-6

    def test_volatility_accuracy(self, metrics):
        pred = np.random.randn(10, 5)
        target = np.random.randn(10, 5)
        result = metrics.volatility_accuracy(pred, target)
        assert "vol_mae" in result
        assert "vol_mape" in result

    def test_wick_accuracy(self, metrics):
        pred = np.column_stack([
            np.random.randn(10), np.random.randn(10) + 1,
            np.random.randn(10) - 1, np.random.randn(10),
        ])
        target = np.column_stack([
            np.random.randn(10), np.random.randn(10) + 1,
            np.random.randn(10) - 1, np.random.randn(10),
        ])
        result = metrics.wick_accuracy(pred, target)
        assert "upper_wick_mae" in result
        assert "lower_wick_mae" in result

    def test_structural_similarity(self, metrics):
        pred = np.random.randn(10, 5)
        target = np.random.randn(10, 5)
        result = metrics.structural_similarity(pred, target)
        assert "structural_mse" in result
        assert "structural_corr" in result

    def test_confidence_calibration(self, metrics):
        pred = np.random.randn(20, 4, 5)
        target = np.random.randn(20, 4, 5)
        conf = np.random.uniform(0.5, 1.0, 20)
        result = metrics.confidence_calibration(pred, target, conf)
        assert "ece" in result
        assert "n_samples" in result

    def test_compute_all(self, metrics):
        pred = np.random.randn(10, 4, 5)
        target = np.random.randn(10, 4, 5)
        conf = np.random.uniform(0.5, 1.0, 10)
        results = metrics.compute_all(pred, target, conf)
        assert "mae" in results
        assert "rmse" in results
        assert "mape" in results
        assert "smape" in results
        assert "directional_accuracy" in results
        assert "correlation" in results
        assert "cosine_similarity" in results
        assert "dtw" in results
        assert "vol_mae" in results
        assert "upper_wick_mae" in results
        assert "structural_mse" in results
        assert "ece" in results
        assert "samples" in results
