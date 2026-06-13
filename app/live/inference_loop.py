import asyncio
import time
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional
from app.live.adapter import LiveDataAdapter, LiveCandle
from app.streaming.manager import ws_manager
from app.services.forecasting import ForecastingEngine
from app.config.settings import config
from app.core.logging import get_logger

logger = get_logger(__name__)


class LiveInferenceLoop:
def __init__(
         self,
         adapter: LiveDataAdapter,
         engine: ForecastingEngine,
         context_length: int = 256,
         prediction_horizon: int = 12,
         num_trajectories: int = 25,
         temperature: float = 1.0,
         top_k: int = 50,
         top_p: float = 0.95,
         poll_interval: float = 2.0,
     ):
        self.adapter = adapter
        self.engine = engine
        self.context_length = context_length
        self.prediction_horizon = prediction_horizon
        self.num_trajectories = num_trajectories
        self.temperature = temperature
        self.top_k = top_k
        self.top_p = top_p
        self.poll_interval = poll_interval

        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._candle_buffer: list[LiveCandle] = []
        self._prediction_history: list[dict] = []

    async def start(self):
        if self._running:
            return
        await self.adapter.connect()
        self._running = True

        recent = await self.adapter.fetch_recent_candles(self.context_length + 100)
        self._candle_buffer = list(recent)

        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"Live loop started: {len(recent)} initial candles")

    async def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        await self.adapter.disconnect()
        logger.info("Live loop stopped")

    async def _run_loop(self):
        while self._running:
            try:
                candle = await self.adapter.poll_new_candle()
                if candle is not None:
                    self._candle_buffer.append(candle)
                    await ws_manager.broadcast_candle(candle.to_dict())
                    logger.info(f"New candle: {candle.timestamp.strftime('%H:%M')} close={candle.close:.2f}")
                    await self._on_new_candle(candle)
                else:
                    await asyncio.sleep(self.poll_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Live loop error: {e}", exc_info=True)
                await asyncio.sleep(self.poll_interval)

    async def _on_new_candle(self, candle: LiveCandle):
        try:
            start = time.perf_counter()

            df = self._build_dataframe()
            if df is None or len(df) < self.context_length + 1:
                logger.debug(f"Insufficient data: {len(df) if df is not None else 0}")
                return

            context = self._build_context(df)
            if context is None:
                return

            # Run inference in thread executor to not block event loop
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(None, self._predict, context, candle)
            if result is None:
                return

            elapsed = result["elapsed"]
            trajectories = result["trajectories"]
            pred_close = result["pred_close"]

            self._prediction_history.append(result["history_record"])

            await ws_manager.broadcast_prediction({
                "timestamp": candle.timestamp.isoformat(),
                "inference_time_ms": round(elapsed, 2),
                "num_trajectories": len(trajectories),
            })
            await ws_manager.broadcast_trajectories(trajectories)

            if len(self._prediction_history) >= 2:
                metrics = self._compute_metrics()
                if metrics:
                    await ws_manager.broadcast_metrics(metrics)

            logger.info(f"Inference: {elapsed:.0f}ms | {len(trajectories)} paths")

        except Exception as e:
            logger.error(f"Inference failed: {e}", exc_info=True)

    def _predict(self, context: pd.DataFrame, candle: LiveCandle) -> Optional[dict]:
        """Run synchronously in executor thread."""
        try:
            x_timestamp = pd.Series(
                [c.timestamp for c in self._candle_buffer[-self.context_length:]]
            )
            y_timestamp = pd.Series([
                x_timestamp.iloc[-1] + timedelta(minutes=5 * (i + 1))
                for i in range(self.prediction_horizon)
            ])

            t0 = time.perf_counter()
            pred_df = self.engine.predictor.predict(
                df=context,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=self.prediction_horizon,
                T=self.temperature,
                top_k=self.top_k,
                top_p=self.top_p,
                sample_count=1,
                verbose=False,
            )
            elapsed = (time.perf_counter() - t0) * 1000

            trajectories = []
            for step in range(len(pred_df)):
                row = pred_df.iloc[step]
                trajectories.append({
                    "timestamp": pred_df.index[step].isoformat(),
                    "open": round(float(row["open"]), 2),
                    "high": round(float(row["high"]), 2),
                    "low": round(float(row["low"]), 2),
                    "close": round(float(row["close"]), 2),
                })

            pred_close = float(np.mean([t["close"] for t in trajectories]))

            return {
                "elapsed": elapsed,
                "trajectories": trajectories,
                "pred_close": pred_close,
                "history_record": {
                    "timestamp": candle.timestamp.isoformat(),
                    "close": candle.close,
                    "predicted_close": pred_close,
                    "inference_time_ms": round(elapsed, 2),
                },
            }

        except Exception as e:
            logger.error(f"Prediction error: {e}", exc_info=True)
            return None

    def _build_dataframe(self):
        records = [c.to_dict() for c in self._candle_buffer]
        df = pd.DataFrame(records)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        df = df.drop_duplicates(subset=["timestamp"])
        return df

    def _build_context(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        if len(df) < self.context_length:
            return None
        ctx = df[["open", "high", "low", "close", "volume"]].iloc[-self.context_length:].copy()
        ctx["amount"] = ctx["close"] * ctx["volume"]
        return ctx

    def _compute_metrics(self) -> dict:
        history = self._prediction_history
        n = len(history)
        if n < 2:
            return {}

        recent = history[-min(n, 50):]
        predicted = np.array([p["predicted_close"] for p in recent])
        actual = np.array([p["close"] for p in recent])

        if len(predicted) < 2:
            return {}

        pred_diff = np.diff(predicted)
        actual_diff = np.diff(actual)
        da = float(np.mean((pred_diff * actual_diff) > 0) * 100) if len(pred_diff) > 0 else 0.0
        mae = float(np.mean(np.abs(predicted - actual))) if len(predicted) > 0 else 0.0

        return {
            "directional_accuracy": round(da, 1),
            "mae": round(mae, 4),
            "avg_inference_time_ms": round(
                np.mean([p["inference_time_ms"] for p in recent]), 1
            ),
            "num_predictions": len(recent),
            "confidence_calibration": 0.0,
        }

    @property
    def candle_count(self) -> int:
        return len(self._candle_buffer)

    @property
    def is_running(self) -> bool:
        return self._running