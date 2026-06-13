import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router, initialize as init_routes


@pytest.fixture
def test_app():
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api/v1")

    from app.inference.model import KronosInferenceModel
    from app.inference.tokenizer import KronosTokenizerWrapper
    from app.data.pipeline import DataPipeline
    from app.services.forecasting import ForecastingEngine
    from app.services.replay import ReplayEngine
    from app.services.storage import PredictionStorage, MetricsStorage

    model = KronosInferenceModel()
    model._loaded = False
    model.device = "cpu"

    tokenizer = KronosTokenizerWrapper()
    tokenizer.tokenizer = None
    tokenizer.device = "cpu"

    pipeline = DataPipeline()
    storage = PredictionStorage(base_path="/tmp/test_preds_api")
    metrics_storage = MetricsStorage(base_path="/tmp/test_metrics_api")
    engine = ForecastingEngine(
        inference_model=model,
        tokenizer_wrapper=tokenizer,
        storage=storage,
    )
    replay = ReplayEngine(
        pipeline=pipeline,
        forecast_engine=engine,
        storage=storage,
        metrics_storage=metrics_storage,
    )

    init_routes(
        model=model,
        tokenizer=tokenizer,
        pipeline=pipeline,
        engine=engine,
        replay=replay,
    )

    @app.get("/")
    async def root():
        return {"service": "kronos-forecast", "version": "0.2.0", "status": "running"}

    return app


@pytest.fixture
def client(test_app):
    with TestClient(test_app) as c:
        yield c


class TestAPI:
    def test_root(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["service"] == "kronos-forecast"

    def test_health(self, client):
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["model_loaded"] is False

    def test_model_status(self, client):
        resp = client.get("/api/v1/model/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["loaded"] is False

    def test_predict_no_data(self, client):
        resp = client.post("/api/v1/predict", json={})
        assert resp.status_code in (500, 503)

    def test_cors_headers(self, client):
        resp = client.options(
            "/api/v1/health",
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code in (200, 405)

    def test_replay_status(self, client):
        resp = client.get("/api/v1/replay/status")
        assert resp.status_code == 200

    def test_predictions_latest(self, client):
        resp = client.get("/api/v1/predictions/latest")
        assert resp.status_code == 200

    def test_metrics_latest(self, client):
        resp = client.get("/api/v1/metrics/latest")
        assert resp.status_code == 200
