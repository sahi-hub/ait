# ⚡ Kronos — ML Time Series Forecasting Service

<div align="center">

**[Production]** · **[FastAPI]** · **[PyTorch]** · **[React]** · **[Next.js]**

*A full-stack machine learning forecasting system with real-time inference API, interactive dashboard, and extensible model architecture*

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.x-61DAFB)](https://react.dev)
[![Next.js](https://img.shields.io/badge/Next.js-14.x-black)](https://nextjs.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## 📖 Overview

Kronos is a **production-grade time series forecasting service** that exposes ML model inference through a REST API with a real-time React dashboard. Designed for financial, operational, and general time series applications where predictions need to be served reliably and updated through live WebSocket connections.

Key capabilities:

- **Multi-model inference** — hot-swap between trained model checkpoints without service restart
- **Live streaming** — WebSocket-based real-time prediction updates to connected dashboards
- **Feature pipeline** — Automated feature engineering with sequence generation
- **Model management** — Versioned checkpoints, configuration-as-code, and A/B testing support
- **Replay system** — Historical forecasting accuracy validation and backtesting

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Client Layer                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐          │
│  │ Dashboard│  │ REST API │  │ WebSocket     │          │
│  │ (Next.js)│  │ Clients  │  │ Subscribers   │          │
│  └────┬─────┘  └────┬─────┘  └──────┬───────┘          │
├───────┼─────────────┼───────────────┼───────────────────┤
│       │             │               │                    │
│  ┌────▼─────────────▼───────────────▼───────┐           │
│  │           FastAPI Application             │           │
│  │  ┌──────────────────────────────────┐    │           │
│  │  │         API Routes                │    │           │
│  │  │  /forecast  /replay  /models      │    │           │
│  │  └─────────────┬────────────────────┘    │           │
│  │                │                          │           │
│  │  ┌─────────────▼────────────────────┐    │           │
│  │  │       Inference Engine           │    │           │
│  │  │  Manager → Model → Tokenizer     │    │  Service  │
│  │  └─────────────┬────────────────────┘    │  Layer    │
│  │                │                          │           │
│  │  ┌─────────────▼────────────────────┐    │           │
│  │  │       Service Layer              │    │           │
│  │  │  Forecasting  Replay  Storage     │    │           │
│  │  └─────────────┬────────────────────┘    │           │
│  │                │                          │           │
│  │  ┌─────────────▼────────────────────┐    │           │
│  │  │       Data Pipeline              │    │           │
│  │  │  Features  Loader  Sequences      │    │           │
│  │  └──────────────────────────────────┘    │           │
│  └──────────────────────────────────────────┘           │
│                                                          │
│  ┌────────────────────────────────────┐                 │
│  │         Model Registry             │                 │
│  │  Kronos-base  Kronos-Tokenizer    │                 │
│  └────────────────────────────────────┘                 │
└─────────────────────────────────────────────────────────┘
```

## 🗂 Project Structure

```
ait/
├── app/                       # FastAPI application
│   ├── main.py                # Application entrypoint (uvicorn)
│   ├── api/
│   │   ├── routes.py          # REST endpoint definitions
│   │   └── schemas.py         # Pydantic request/response models
│   ├── config/
│   │   ├── config.py          # App configuration
│   │   └── settings.py        # Environment settings
│   ├── core/
│   │   └── logging.py         # Structured logging
│   ├── data/
│   │   ├── features.py        # Feature engineering
│   │   ├── loader.py          # Data loading
│   │   ├── pipeline.py        # ETL pipeline
│   │   └── sequences.py       # Sequence generation
│   ├── evaluation/
│   │   └── metrics.py         # Forecast accuracy metrics
│   ├── inference/
│   │   ├── manager.py         # Model lifecycle management
│   │   ├── model.py           # Model wrapper
│   │   └── tokenizer.py       # Tokenizer wrapper
│   ├── live/
│   │   ├── adapter.py         # Live inference adapter
│   │   └── inference_loop.py  # Real-time prediction loop
│   ├── models/
│   │   ├── enums.py           # Model type enumerations
│   │   ├── schemas.py         # Model data schemas
│   │   └── kronos/
│   │       ├── kronos.py      # Main model class
│   │       └── module.py      # PyTorch nn.Module
│   ├── services/
│   │   ├── forecasting.py     # Forecast generation
│   │   ├── replay.py          # Historical replay/backtest
│   │   └── storage.py         # Storage abstraction
│   ├── streaming/
│   │   └── manager.py         # WebSocket stream management
│   └── utils/
│       └── helpers.py         # Utility functions
├── configs/
│   └── config.yaml            # YAML configuration
├── frontend/                  # Next.js dashboard
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx     # Root layout
│   │   │   ├── page.tsx       # Dashboard page
│   │   │   └── globals.css    # Global styles
│   │   ├── components/
│   │   │   ├── Chart.tsx      # Time series chart
│   │   │   ├── ControlBar.tsx # Model selector/controls
│   │   │   └── MetricsPanel.tsx # Accuracy metrics
│   │   └── lib/
│   │       ├── types.ts       # TypeScript types
│   │       └── websocket.ts   # WebSocket client
│   ├── next.config.js
│   ├── package.json
│   └── tailwind.config.ts
├── models/                    # Trained models (not in repo)
├── checkpoints/               # Training checkpoints
├── datasets/                  # Training/eval datasets
├── notebooks/                 # Jupyter research notebooks
├── outputs/                   # Generated forecasts
├── tests/
│   ├── test_api.py            # API endpoint tests
│   ├── test_data.py           # Data pipeline tests
│   ├── test_evaluation.py     # Metrics tests
│   ├── test_inference.py      # Inference engine tests
│   └── conftest.py            # Pytest fixtures
└── requirements.txt           # Python dependencies
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+ (for frontend)
- PyTorch 2.x
- 8GB+ RAM (16GB recommended for full model)

### Backend Setup

```bash
git clone https://github.com/sahi-hub/ait.git
cd ait
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Start the API server
python -m app.main
```

API available at `http://localhost:8000`

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Dashboard available at `http://localhost:3000`

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/forecast` | Generate time series forecast |
| `POST` | `/replay` | Run historical backtest |
| `GET` | `/models` | List available model checkpoints |
| `POST` | `/models/load` | Hot-swap active model |
| `GET` | `/metrics` | Current model accuracy metrics |
| `WS` | `/ws/live` | WebSocket for real-time predictions |

## 🔧 Configuration

Configuration via `configs/config.yaml`:

```yaml
server:
  host: "127.0.0.1"
  port: 8000

model:
  default: "kronos-base"
  checkpoint_dir: "checkpoints/"

streaming:
  buffer_size: 64
  update_interval_ms: 100
```

## 🛡 Security

- **Localhost binding** — service listens on `127.0.0.1` by default
- **UFW firewall** — active on deployment machine
- **No external exposure** — designed for local development or authenticated reverse proxy
- **Input validation** — all API inputs validated via Pydantic schemas

## 📊 Current Status

| Component | Status |
|-----------|--------|
| Inference engine | Operational |
| REST API | Operational |
| React dashboard | Built |
| WebSocket streaming | Built |
| Model checkpoints | Available (download separately) |
| Production deployment | Local development only |

## 📝 License

MIT — Sahir Veerancheri. See [LICENSE](LICENSE).
