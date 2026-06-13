from pydantic import BaseModel, Field
from datetime import datetime
import numpy as np


class OHLCVRecord(BaseModel):
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


from pydantic import ConfigDict

class CandleBatch(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    timestamps: list[datetime]
    open: list[float]
    high: list[float]
    low: list[float]
    close: list[float]
    volume: list[float]

    @property
    def length(self) -> int:
        return len(self.timestamps)

    def to_dict(self) -> dict:
        return {
            "timestamp": [t.isoformat() for t in self.timestamps],
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
        }


class FeatureFrame(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    timestamps: list[datetime]
    features: np.ndarray
    feature_names: list[str]


class ContextWindow(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    timestamps: list[datetime]
    prices: np.ndarray
    features: np.ndarray
    feature_names: list[str]

    @property
    def length(self) -> int:
        return len(self.timestamps)


class Prediction(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    timestamp: datetime
    context_start: datetime
    context_end: datetime
    prediction_timestamps: list[datetime]
    prices: list[list[float]]
    confidence: float
    metadata: dict = {}


class PredictionBatch(BaseModel):
    predictions: list[Prediction]
    model_name: str
    model_version: str
    inference_time_ms: float
    config_snapshot: dict = {}
