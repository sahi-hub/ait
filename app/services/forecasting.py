import time
import numpy as np
import pandas as pd
import torch
from typing import Optional
from datetime import datetime
from app.inference.model import KronosInferenceModel
from app.inference.tokenizer import KronosTokenizerWrapper
from app.models.kronos import KronosPredictor
from app.services.storage import PredictionStorage
from app.models.schemas import Prediction
from app.utils.helpers import generate_id, now_utc, round_floats
from app.config.settings import config
from app.core.logging import get_logger

logger = get_logger(__name__)


class ForecastingEngine:
    def __init__(
        self,
        inference_model: KronosInferenceModel,
        tokenizer_wrapper: KronosTokenizerWrapper,
        storage: Optional[PredictionStorage] = None,
        cfg=None,
    ):
        self.inference = inference_model
        self.tokenizer = tokenizer_wrapper
        self.storage = storage or PredictionStorage()
        self.cfg = cfg or config
        self.predictor: Optional[KronosPredictor] = None
        self._init_predictor()

    def _init_predictor(self, max_context: int = 512):
        if self.predictor is not None:
            return
        if self.inference.model is None:
            logger.warning("Model not loaded, cannot initialize predictor")
            return
        self.predictor = KronosPredictor(
            model=self.inference.model,
            tokenizer=self.inference.tokenizer,
            device=self.inference.device,
            max_context=max_context,
        )
        logger.info(f"KronosPredictor initialized on {self.inference.device}")

    def predict_deterministic(
        self,
        df: pd.DataFrame,
        x_timestamp: pd.Series,
        y_timestamp: pd.Series,
        pred_len: int = 12,
        context_len: int = 512,
    ) -> Prediction:
        start_time = time.perf_counter()
        self._init_predictor(max_context=context_len)

        pred_df = self.predictor.predict(
            df=df,
            x_timestamp=x_timestamp,
            y_timestamp=y_timestamp,
            pred_len=pred_len,
            T=1.0,
            top_k=0,
            top_p=1.0,
            sample_count=1,
            verbose=False,
        )

        inference_time = (time.perf_counter() - start_time) * 1000
        prices = pred_df.values.tolist()

        pred = Prediction(
            id=generate_id(),
            timestamp=now_utc(),
            context_start=x_timestamp.iloc[0].to_pydatetime(),
            context_end=x_timestamp.iloc[-1].to_pydatetime(),
            prediction_timestamps=list(pred_df.index),
            prices=prices,
            confidence=1.0,
            metadata={
                "mode": "deterministic",
                "inference_time_ms": round(inference_time, 2),
                "device": self.inference.device,
                "context_length": context_len,
                "prediction_horizon": pred_len,
                "sample_count": 1,
                "T": 1.0,
                "top_k": 0,
                "top_p": 1.0,
            },
        )
        logger.info(f"Deterministic prediction {pred.id}: {inference_time:.1f}ms")
        return pred

    def predict_stochastic(
        self,
        df: pd.DataFrame,
        x_timestamp: pd.Series,
        y_timestamp: pd.Series,
        pred_len: int = 12,
        context_len: int = 512,
        temperature: float = 1.0,
        top_k: int = 50,
        top_p: float = 0.95,
        num_samples: int = 5,
    ) -> list[Prediction]:
        start_time = time.perf_counter()
        self._init_predictor(max_context=context_len)

        all_prices = []
        for i in range(num_samples):
            pred_df = self.predictor.predict(
                df=df,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=pred_len,
                T=temperature,
                top_k=top_k,
                top_p=top_p,
                sample_count=1,
                verbose=False,
            )
            all_prices.append(pred_df.values.tolist())

        inference_time = (time.perf_counter() - start_time) * 1000

        predictions = []
        for i in range(num_samples):
            pred = Prediction(
                id=generate_id(f"stoch_{i}"),
                timestamp=now_utc(),
                context_start=x_timestamp.iloc[0].to_pydatetime(),
                context_end=x_timestamp.iloc[-1].to_pydatetime(),
                prediction_timestamps=list(pred_df.index),
                prices=all_prices[i],
                confidence=1.0 - min(temperature / 10, 0.5),
                metadata={
                    "mode": "stochastic",
                    "sample": i,
                    "temperature": temperature,
                    "top_k": top_k,
                    "top_p": top_p,
                    "inference_time_ms": round(inference_time / num_samples, 2),
                    "device": self.inference.device,
                    "context_length": context_len,
                    "prediction_horizon": pred_len,
                    "sample_count": num_samples,
                },
            )
            predictions.append(pred)

        logger.info(
            f"Stochastic: {num_samples} samples, "
            f"temp={temperature}, top_k={top_k}, top_p={top_p}, "
            f"total={inference_time:.1f}ms"
        )
        return predictions

    def predict_monte_carlo(
        self,
        df: pd.DataFrame,
        x_timestamp: pd.Series,
        y_timestamp: pd.Series,
        num_paths: int = 100,
        pred_len: int = 12,
        context_len: int = 512,
    ) -> list[Prediction]:
        paths = self.predict_stochastic(
            df=df,
            x_timestamp=x_timestamp,
            y_timestamp=y_timestamp,
            pred_len=pred_len,
            context_len=context_len,
            temperature=1.0,
            top_k=50,
            top_p=0.95,
            num_samples=num_paths,
        )
        logger.info(f"Monte Carlo: {num_paths} paths generated")
        return paths

    def save_prediction(self, pred: Prediction) -> dict:
        data = {
            "id": pred.id,
            "timestamp": pred.timestamp.isoformat(),
            "context_start": pred.context_start.isoformat(),
            "context_end": pred.context_end.isoformat(),
            "prediction_timestamps": [t.isoformat() for t in pred.prediction_timestamps],
            "prices": round_floats(pred.prices),
            "confidence": pred.confidence,
            "metadata": pred.metadata,
        }
        self.storage.save_json(pred.id, data)
        self.storage.save_parquet(
            pred.id,
            pred.prediction_timestamps,
            pred.prices,
            pred.metadata,
        )
        return data

    @torch.no_grad()
    def generate_from_raw(
        self,
        prices: np.ndarray,
        price_stamp: np.ndarray,
        future_stamp: np.ndarray,
        pred_len: int = 12,
        temperature: float = 1.0,
        top_k: int = 0,
        top_p: float = 0.99,
        num_samples: int = 1,
    ) -> np.ndarray:
        self._init_predictor()
        return self.predictor.generate(
            x=prices[np.newaxis, :],
            x_stamp=price_stamp[np.newaxis, :],
            y_stamp=future_stamp[np.newaxis, :],
            pred_len=pred_len,
            T=temperature,
            top_k=top_k,
            top_p=top_p,
            sample_count=num_samples,
            verbose=False,
        )
