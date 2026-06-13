from pydantic import BaseModel, Field
from typing import Optional, Literal


class PredictRequest(BaseModel):
    context_length: Optional[int] = None
    prediction_horizon: Optional[int] = None
    temperature: Optional[float] = None
    top_k: Optional[int] = None
    top_p: Optional[float] = None
    num_samples: int = Field(default=1, ge=1, le=100)
    mode: Literal["deterministic", "stochastic"] = "deterministic"


class PredictResponse(BaseModel):
    prediction_id: str
    status: str = "success"
    model: str
    context_length: int
    prediction_horizon: int
    predictions: list
    inference_time_ms: float
    message: str = ""


class ReplayRequest(BaseModel):
    context_length: Optional[int] = None
    prediction_horizon: Optional[int] = None
    step: int = Field(default=1, ge=1)
    max_steps: Optional[int] = None
    label: Optional[str] = "api_replay"


class ReplayStatusResponse(BaseModel):
    running: bool
    progress: int
    total: int


class HealthResponse(BaseModel):
    status: str = "ok"
    model_loaded: bool
    device: str
    uptime_seconds: float


class ModelStatusResponse(BaseModel):
    model: str
    loaded: bool
    device: str
    dtype: str
    context_length: int
    prediction_horizon: int
    gpu_memory_used_gb: Optional[float] = None
    uptime_seconds: float


class LiveStatusResponse(BaseModel):
    running: bool
    candles: int
    predictions: int
    websocket_clients: int


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
    code: str = "UNKNOWN_ERROR"
