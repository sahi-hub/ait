import uvicorn
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config.settings import config
from app.core.logging import setup_logging, get_logger
from app.data.pipeline import DataPipeline
from app.inference.model import KronosInferenceModel
from app.inference.tokenizer import KronosTokenizerWrapper
from app.services.forecasting import ForecastingEngine
from app.services.replay import ReplayEngine
from app.services.storage import PredictionStorage, MetricsStorage
from app.api.routes import router, initialize

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Kronos Forecasting System")
    config.ensure_dirs()

    pipeline = DataPipeline()
    logger.info("Data pipeline initialized")

    inference_model = KronosInferenceModel()
    inference_model.load()
    logger.info("Kronos model loaded")

    tokenizer_wrapper = KronosTokenizerWrapper()
    tokenizer_wrapper.load(
        tokenizer=inference_model.tokenizer,
        device=inference_model.device,
    )
    logger.info("Tokenizer wrapper initialized")

    storage = PredictionStorage()
    metrics_storage = MetricsStorage()
    forecast_engine = ForecastingEngine(
        inference_model=inference_model,
        tokenizer_wrapper=tokenizer_wrapper,
        storage=storage,
    )
    logger.info("Forecasting engine initialized")

    replay_engine = ReplayEngine(
        pipeline=pipeline,
        forecast_engine=forecast_engine,
        storage=storage,
        metrics_storage=metrics_storage,
    )

    initialize(
        model=inference_model,
        tokenizer=tokenizer_wrapper,
        pipeline=pipeline,
        engine=forecast_engine,
        replay=replay_engine,
    )

    logger.info("System initialization complete")
    yield

    logger.info("Shutting down Kronos Forecasting System")


def create_app() -> FastAPI:
    setup_logging(
        level=config.logging.level,
        log_dir=config.paths.logs,
        format=config.logging.format,
        file_retention_days=config.logging.file_retention_days,
    )

    config.ensure_dirs()

    app = FastAPI(
        title="Kronos Forecasting System",
        version=config.app.version,
        description="GPU-accelerated AI forecasting with Kronos foundation model",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.api.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router, prefix="/api/v1")

    frontend_dist = Path("frontend/out")
    if frontend_dist.exists():
        @app.get("/{full_path:path}")
        @app.head("/{full_path:path}")
        async def serve_frontend(full_path: str):
            if full_path.startswith("api/"):
                return {"error": "not found"}, 404
            file = frontend_dist / full_path
            if file.exists() and file.is_file():
                return FileResponse(file)
            index = frontend_dist / "index.html"
            if index.exists():
                return FileResponse(index)
            return {"error": "frontend not found"}
        logger.info(f"Serving frontend from {frontend_dist}")
    else:
        @app.get("/")
        async def root():
            return {
                "service": config.app.name,
                "version": config.app.version,
                "status": "running",
                "frontend": "not built — run: cd frontend && npm i && npm run build",
            }

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=config.api.host,
        port=config.api.port,
        reload=config.app.environment == "development",
        workers=config.api.workers,
    )
