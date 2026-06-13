# Kronos Forecasting System

Research-grade AI forecasting infrastructure built on the Kronos foundation model.

## Architecture

```
project_root/
├── app/
│   ├── api/           # FastAPI endpoints
│   ├── config/        # Pydantic + YAML config system
│   ├── core/          # Logging, shared utilities
│   ├── data/          # OHLCV pipeline, feature engineering, sequences
│   ├── inference/     # Kronos model loading + tokenizer
│   ├── models/        # Pydantic schemas, enums
│   ├── services/      # Forecasting engine, storage
│   ├── utils/         # Helpers
│   └── evaluation/    # Metrics
├── datasets/          # Raw and processed data
├── logs/              # Application logs
├── outputs/           # Predictions and metrics
├── notebooks/         # Research notebooks
├── tests/             # Test suite
└── configs/           # YAML configuration
```

## Setup

```bash
# Python 3.11+ required
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration

Edit `configs/config.yaml` for all settings:

```yaml
data:
  context_length: 512      # candles per sequence
  prediction_horizon: 12   # candles to predict ahead

model:
  device: auto             # auto | cpu | cuda
  dtype: float16           # float16 | float32 | bfloat16
```

## Usage

### Data Pipeline

```python
from app.data.pipeline import DataPipeline

pipeline = DataPipeline()
df = pipeline.run()                          # load + feature engineer
contexts, targets, ct, tt = pipeline.create_sequences(df)
```

### Inference

```python
from app.inference.model import KronosModel

model = KronosModel()
model.load()
```

### Forecasting

```python
from app.services.forecasting import ForecastingEngine

engine = ForecastingEngine(model, tokenizer, seq_gen)
pred = engine.predict_deterministic(context, timestamps, horizon=12)
```

### API Server

```bash
python -m app.main
# Server at http://0.0.0.0:8000
# Docs at http://0.0.0.0:8000/docs
```

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/health` | System health |
| GET | `/api/v1/model/status` | Model status + GPU metrics |
| POST | `/api/v1/predict` | Run inference |

### Prediction Request

```json
POST /api/v1/predict
{
  "mode": "stochastic",
  "num_samples": 10,
  "temperature": 0.8,
  "top_k": 50,
  "top_p": 0.95,
  "prediction_horizon": 12
}
```

## Testing

```bash
pytest tests/ -v --cov=app
```

## Module Overview

| Module | Purpose |
|--------|---------|
| `app/data/loader.py` | CSV loading, schema validation, timestamp normalization |
| `app/data/features.py` | Technical feature engineering (ATR, RSI, wick ratios, sessions) |
| `app/data/sequences.py` | Sliding window sequence generation with z-score normalization |
| `app/inference/model.py` | Kronos model loading with GPU/CPU support |
| `app/inference/tokenizer.py` | Price-to-token encoding/decoding |
| `app/services/forecasting.py` | Deterministic, stochastic, and Monte Carlo prediction |
| `app/services/storage.py` | Parquet + JSON prediction persistence |
| `app/evaluation/metrics.py` | MAE, RMSE, SMAPE, directional accuracy |

## Design Principles

- **Modular**: Each component is independently testable and replaceable
- **GPU-optimized**: Automatic CUDA detection, mixed precision support
- **Extensible**: Config-driven, easy to add new models, features, or modes
- **Observable**: Structured JSON logging with timing and GPU metrics
- **Future-proof**: Monte Carlo, RL, and multi-model hooks are baked into the architecture
