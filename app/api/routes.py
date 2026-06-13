from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from app.api.schemas import (
    PredictRequest, PredictResponse,
    ReplayRequest, ReplayStatusResponse,
    HealthResponse, ModelStatusResponse,
)
from app.config.settings import config
from app.core.logging import get_logger
from app.data.pipeline import DataPipeline
from app.services.forecasting import ForecastingEngine
from app.services.replay import ReplayEngine
from app.inference.model import KronosInferenceModel
from app.inference.tokenizer import KronosTokenizerWrapper
from app.services.storage import PredictionStorage, MetricsStorage
from app.streaming.manager import ws_manager
from app.live.adapter import MockMT5Adapter
from app.live.inference_loop import LiveInferenceLoop
from app.utils.helpers import now_utc
import time
import pandas as pd

logger = get_logger(__name__)

router = APIRouter()

_start_time = time.time()

_model: KronosInferenceModel = None
_tokenizer: KronosTokenizerWrapper = None
_pipeline: DataPipeline = None
_engine: ForecastingEngine = None
_replay: ReplayEngine = None
_live_loop: LiveInferenceLoop = None


def initialize(
    model: KronosInferenceModel,
    tokenizer: KronosTokenizerWrapper,
    pipeline: DataPipeline,
    engine: ForecastingEngine,
    replay: ReplayEngine,
):
    global _model, _tokenizer, _pipeline, _engine, _replay
    _model = model
    _tokenizer = tokenizer
    _pipeline = pipeline
    _engine = engine
    _replay = replay


@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        model_loaded=_model.loaded if _model else False,
        device=_model.device if _model else "unknown",
        uptime_seconds=time.time() - _start_time,
    )


@router.get("/model/status", response_model=ModelStatusResponse)
async def model_status():
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not initialized")
    return ModelStatusResponse(
        model=config.model.name,
        loaded=_model.loaded,
        device=_model.device,
        dtype=str(config.model.dtype),
        context_length=config.data.context_length,
        prediction_horizon=config.data.prediction_horizon,
        gpu_memory_used_gb=_model.gpu_memory_used,
        uptime_seconds=time.time() - _start_time,
    )


@router.post("/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    if _engine is None:
        raise HTTPException(status_code=503, detail="Forecasting engine not initialized")

    try:
        df = _pipeline.run()
        features = [c for c in df.columns if c != "timestamp"]
        context_len = request.context_length or config.data.context_length
        horizon = request.prediction_horizon or config.data.prediction_horizon

        context_df = df[features].iloc[-context_len:]
        x_timestamp = df["timestamp"].iloc[-context_len:]
        y_timestamp = generate_future_timestamps(df["timestamp"].iloc[-1], horizon)

        if request.mode == "deterministic":
            pred = _engine.predict_deterministic(
                df=context_df,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=horizon,
                context_len=context_len,
            )
            predictions = [pred]
        else:
            predictions = _engine.predict_stochastic(
                df=context_df,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=horizon,
                context_len=context_len,
                temperature=request.temperature or config.inference.temperature,
                top_k=request.top_k or config.inference.top_k,
                top_p=request.top_p or config.inference.top_p,
                num_samples=request.num_samples,
            )

        saved = []
        for p in predictions:
            _engine.save_prediction(p)
            saved.append(p.model_dump())

        total_time = sum(
            p.metadata.get("inference_time_ms", 0) for p in predictions
        )

        return PredictResponse(
            prediction_id=predictions[0].id,
            status="success",
            model=config.model.name,
            context_length=context_len,
            prediction_horizon=horizon,
            predictions=saved,
            inference_time_ms=total_time / len(predictions),
            message=f"Generated {len(predictions)} prediction(s)",
        )

    except Exception as e:
        logger.error(f"Prediction failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/replay/run")
async def run_replay(request: ReplayRequest, background_tasks: BackgroundTasks):
    if _replay is None:
        raise HTTPException(status_code=503, detail="Replay engine not initialized")
    try:
        df = _pipeline.run()
        results = _replay.run(
            df=df,
            context_length=request.context_length or config.data.context_length,
            prediction_horizon=request.prediction_horizon or config.data.prediction_horizon,
            step=request.step or 1,
            max_steps=request.max_steps,
            label=request.label or "api_replay",
        )
        return {"status": "completed", "results": results}
    except Exception as e:
        logger.error(f"Replay failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/replay/status")
async def replay_status():
    if _replay is None:
        return {"running": False, "progress": 0, "total": 0}
    return _replay.status


@router.get("/predictions/latest")
async def get_latest_predictions(limit: int = 10):
    storage = PredictionStorage()
    ids = storage.list_predictions()
    ids.sort(reverse=True)
    results = []
    for pid in ids[:limit]:
        data = storage.load(pid)
        if data:
            results.append({"id": pid, "data": data})
    return {"predictions": results, "count": len(results)}


@router.get("/metrics/latest")
async def get_latest_metrics():
    storage = MetricsStorage()
    return storage.load_all()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(ws)
    except Exception:
        await ws_manager.disconnect(ws)


@router.post("/live/start")
async def live_start():
    global _live_loop
    if _live_loop and _live_loop.is_running:
        return {"status": "already_running", "candles": _live_loop.candle_count}

    adapter = MockMT5Adapter()
    _live_loop = LiveInferenceLoop(
        adapter=adapter,
        engine=_engine,
        context_length=config.data.context_length,
        prediction_horizon=config.data.prediction_horizon,
        num_trajectories=config.inference.num_samples,
        temperature=config.inference.temperature,
        top_k=config.inference.top_k,
        top_p=config.inference.top_p,
    )
    await _live_loop.start()
    return {"status": "started", "source": adapter.name}


@router.post("/live/stop")
async def live_stop():
    global _live_loop
    if _live_loop and _live_loop.is_running:
        await _live_loop.stop()
    return {"status": "stopped"}


@router.get("/live/status")
async def live_status():
    if not _live_loop:
        return {"running": False, "candles": 0, "predictions": 0}
    return {
        "running": _live_loop.is_running,
        "candles": _live_loop.candle_count,
        "predictions": len(_live_loop._prediction_history) if hasattr(_live_loop, '_prediction_history') else 0,
        "websocket_clients": ws_manager.client_count,
    }


def generate_future_timestamps(last_timestamp: pd.Timestamp, horizon: int) -> pd.Series:
    if isinstance(last_timestamp, str):
        last_timestamp = pd.Timestamp(last_timestamp)
    future = [last_timestamp + pd.Timedelta(minutes=5 * (i + 1)) for i in range(horizon)]
    return pd.Series(future)
