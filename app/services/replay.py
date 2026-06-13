import time
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional
from app.data.pipeline import DataPipeline
from app.services.forecasting import ForecastingEngine
from app.services.storage import PredictionStorage, MetricsStorage
from app.evaluation.metrics import ForecastMetrics
from app.utils.helpers import generate_id, now_utc, round_floats
from app.config.settings import config
from app.core.logging import get_logger

logger = get_logger(__name__)


class ReplayEngine:
    def __init__(
        self,
        pipeline: DataPipeline,
        forecast_engine: ForecastingEngine,
        storage: Optional[PredictionStorage] = None,
        metrics_storage: Optional[MetricsStorage] = None,
        cfg=None,
    ):
        self.pipeline = pipeline
        self.engine = forecast_engine
        self.storage = storage or PredictionStorage()
        self.metrics_storage = metrics_storage or MetricsStorage()
        self.cfg = cfg or config
        self.metrics = ForecastMetrics()
        self._status = {"running": False, "progress": 0, "total": 0}

    def run(
        self,
        df: Optional[pd.DataFrame] = None,
        context_length: int = 512,
        prediction_horizon: int = 12,
        step: int = 1,
        max_steps: Optional[int] = None,
        label: str = "replay",
    ) -> dict:
        if df is None:
            df = self.pipeline.run()

        self._status["running"] = True
        self._status["total"] = len(df)
        replay_id = generate_id(f"replay_{label}")

        start_idx = context_length
        total_steps = (len(df) - start_idx - prediction_horizon) // step + 1
        if max_steps is not None:
            total_steps = min(total_steps, max_steps)

        logger.info(
            f"Replay start: {total_steps} steps, "
            f"context={context_length}, horizon={prediction_horizon}, step={step}"
        )

        all_predictions = []
        all_errors = []
        step_count = 0

        features_col = [c for c in df.columns if c != "timestamp"]

        for i in range(start_idx, len(df) - prediction_horizon, step):
            if max_steps is not None and step_count >= max_steps:
                break

            context_df = df.iloc[i - context_length : i]
            actual_df = df.iloc[i : i + prediction_horizon]

            x_timestamp = context_df["timestamp"]
            y_timestamp = actual_df["timestamp"]

            step_start = time.perf_counter()

            try:
                pred = self.engine.predict_deterministic(
                    df=context_df[features_col],
                    x_timestamp=x_timestamp,
                    y_timestamp=y_timestamp,
                    pred_len=prediction_horizon,
                    context_len=context_length,
                )

                step_time = (time.perf_counter() - step_start) * 1000

                pred_price = np.array(pred.prices)[:, :4]
                actual_price = actual_df[["open", "high", "low", "close"]].values

                mae = self.metrics.mae(pred_price, actual_price)
                rmse = self.metrics.rmse(pred_price, actual_price)
                da = self.metrics.directional_accuracy(pred_price, actual_price)
                corr = self.metrics.correlation(pred_price, actual_price)

                record = {
                    "replay_id": replay_id,
                    "step": step_count,
                    "timestamp": y_timestamp.iloc[0].isoformat(),
                    "prediction_id": pred.id,
                    "context_start": x_timestamp.iloc[0].isoformat(),
                    "context_end": x_timestamp.iloc[-1].isoformat(),
                    "prediction_timestamps": [t.isoformat() for t in pred.prediction_timestamps],
                    "predicted_prices": round_floats(pred.prices),
                    "actual_prices": round_floats(actual_price.tolist()),
                    "mae": round(float(mae), 6),
                    "rmse": round(float(rmse), 6),
                    "directional_accuracy": round(float(da), 4),
                    "correlation": round(float(corr), 4),
                    "confidence": pred.confidence,
                    "inference_time_ms": round(step_time, 2),
                    "inference_metadata": pred.metadata,
                }
                all_predictions.append(record)
                all_errors.append({"mae": mae, "rmse": rmse, "da": da, "corr": corr})

            except Exception as e:
                logger.error(f"Replay step {step_count} failed: {e}")
                record = {
                    "replay_id": replay_id,
                    "step": step_count,
                    "timestamp": y_timestamp.iloc[0].isoformat(),
                    "error": str(e),
                }
                all_predictions.append(record)

            step_count += 1
            self._status["progress"] = step_count

            if step_count % 10 == 0:
                avg_mae = np.mean([e["mae"] for e in all_errors])
                logger.info(
                    f"Replay [{step_count}/{total_steps}]: "
                    f"avg MAE={avg_mae:.6f}, "
                    f"avg DA={np.mean([e['da'] for e in all_errors]):.2f}%"
                )

        self._status["running"] = False

        results = self._compute_summary(all_errors, all_predictions, replay_id)
        self._save_replay_results(results, all_predictions, label)

        logger.info(
            f"Replay complete: {step_count} steps, "
            f"avg MAE={results['avg_mae']:.6f}, "
            f"avg DA={results['avg_da']:.2f}%"
        )
        return results

    def _compute_summary(self, errors: list[dict], predictions: list[dict],
                         replay_id: str) -> dict:
        if not errors:
            return {"replay_id": replay_id, "steps": 0, "error": "no valid predictions"}

        summary = {
            "replay_id": replay_id,
            "steps": len(errors),
            "avg_mae": float(np.mean([e["mae"] for e in errors])),
            "avg_rmse": float(np.mean([e["rmse"] for e in errors])),
            "avg_da": float(np.mean([e["da"] for e in errors])),
            "avg_corr": float(np.mean([e["corr"] for e in errors])),
            "std_mae": float(np.std([e["mae"] for e in errors])),
            "std_rmse": float(np.std([e["rmse"] for e in errors])),
            "std_da": float(np.std([e["da"] for e in errors])),
            "max_mae": float(max(e["mae"] for e in errors)),
            "min_mae": float(min(e["mae"] for e in errors)),
            "timestamp": now_utc().isoformat(),
        }
        return summary

    def _save_replay_results(self, summary: dict, predictions: list[dict],
                              label: str = "replay"):
        replay_id = summary["replay_id"]

        import json
        pred_path = Path(self.storage.base_path) / f"{replay_id}_steps.json"
        with open(pred_path, "w") as f:
            json.dump(predictions, f, indent=2, default=str)
        logger.info(f"Saved replay steps: {pred_path}")

        self.metrics_storage.save(summary, f"replay_{label}_{replay_id[:8]}")
        logger.info(f"Saved replay summary: {replay_id}")

    @property
    def status(self) -> dict:
        return self._status
