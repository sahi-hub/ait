from pydantic import BaseModel, Field
from typing import Literal, Optional
from pathlib import Path


class DataConfig(BaseModel):
    raw_path: str = "datasets/raw"
    processed_path: str = "datasets/processed"
    file_pattern: str = "*.csv"
    context_length: int = 512
    prediction_horizon: int = 12
    train_split: float = 0.8
    val_split: float = 0.1
    test_split: float = 0.1


class FeaturesConfig(BaseModel):
    compute_returns: bool = True
    compute_atr: bool = True
    compute_volatility: bool = True
    compute_wick_ratios: bool = True
    compute_sessions: bool = True
    atr_period: int = 14
    volatility_window: int = 20


class ModelConfig(BaseModel):
    name: str = "kronos"
    path: str = "models/kronos"
    device: Literal["auto", "cpu", "cuda"] = "auto"
    dtype: Literal["float16", "float32", "bfloat16"] = "float16"
    hub_id: str = "NeoQuasar/Kronos-base"
    tokenizer_hub_id: str = "NeoQuasar/Kronos-Tokenizer-base"
    use_cache: bool = True
    use_lora: bool = False
    lora_path: Optional[str] = None


class InferenceConfig(BaseModel):
    context_length: int = 512
    prediction_horizon: int = 12
    batch_size: int = 1
    temperature: float = 1.0
    top_k: int = 50
    top_p: float = 0.95
    num_samples: int = 1
    max_context: int = 512
    clip: float = 5.0
    use_amp: bool = True


class PathsConfig(BaseModel):
    logs: str = "logs"
    predictions: str = "outputs/predictions"
    metrics: str = "outputs/metrics"
    checkpoints: str = "checkpoints"


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    format: Literal["json", "text"] = "json"
    file_retention_days: int = 30


class APIConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000
    workers: int = 1
    cors_origins: list[str] = ["http://localhost:8000", "http://127.0.0.1:8000"]


class AppConfig(BaseModel):
    name: str = "kronos-forecast"
    version: str = "0.2.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True


class LiveConfig(BaseModel):
    enabled: bool = False
    source: str = "mock"
    symbol: str = "XAUUSD"
    timeframe: str = "M5"
    poll_interval: float = 2.0
    num_trajectories: int = 25


class RootConfig(BaseModel):
    app: AppConfig = Field(default_factory=AppConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    features: FeaturesConfig = Field(default_factory=FeaturesConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    inference: InferenceConfig = Field(default_factory=InferenceConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    live: LiveConfig = Field(default_factory=LiveConfig)

    def resolve_device(self) -> str:
        if self.model.device == "auto":
            import torch
            return "cuda" if torch.cuda.is_available() else "cpu"
        return self.model.device

    def ensure_dirs(self):
        for path_attr in ["raw_path", "processed_path"]:
            Path(getattr(self.data, path_attr)).mkdir(parents=True, exist_ok=True)
        for path_attr in ["logs", "predictions", "metrics", "checkpoints"]:
            Path(getattr(self.paths, path_attr)).mkdir(parents=True, exist_ok=True)
