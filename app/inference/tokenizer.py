import numpy as np
import pandas as pd
import torch
from typing import Optional
from app.models.kronos import KronosTokenizer as RealKronosTokenizer
from app.models.kronos import calc_time_stamps
from app.core.logging import get_logger

logger = get_logger(__name__)


class KronosTokenizerWrapper:
    def __init__(self):
        self.tokenizer: Optional[RealKronosTokenizer] = None
        self.device: str = "cpu"

    def load(self, tokenizer: RealKronosTokenizer, device: str = "cpu"):
        self.tokenizer = tokenizer
        self.device = device
        logger.info("Kronos tokenizer wrapper ready")

    def encode(self, prices: np.ndarray, half: bool = True):
        if self.tokenizer is None:
            logger.warning("No tokenizer loaded")
            raise RuntimeError("Tokenizer not loaded")
        tensor = torch.from_numpy(prices).float().to(self.device)
        return self.tokenizer.encode(tensor, half=half)

    def decode(self, tokens, half: bool = True) -> np.ndarray:
        if self.tokenizer is None:
            raise RuntimeError("Tokenizer not loaded")
        result = self.tokenizer.decode(tokens, half=half)
        return result.cpu().numpy()

    def prepare_inputs(self, prices: np.ndarray, timestamps: pd.Series) -> dict:
        if self.tokenizer is None:
            raise RuntimeError("Tokenizer not loaded")

        device = self.device
        x_tensor = torch.from_numpy(prices).float().to(device)
        time_df = calc_time_stamps(timestamps)
        stamp_tensor = torch.from_numpy(time_df.values.astype(np.float32)).to(device)

        return {
            "prices": x_tensor,
            "stamp": stamp_tensor,
        }

    def tokenize_ohlcv(self, df: pd.DataFrame) -> dict:
        price_cols = ['open', 'high', 'low', 'close']
        vol_col = 'volume'
        amt_col = 'amount'

        if amt_col not in df.columns and vol_col in df.columns:
            df = df.copy()
            df[amt_col] = df[vol_col] * df[price_cols].mean(axis=1)

        feature_cols = price_cols + [vol_col, amt_col]
        prices = df[feature_cols].values.astype(np.float32)
        timestamps = df['timestamp'] if 'timestamp' in df.columns else df.index

        tokens = self.encode(prices, half=True)
        s1_ids, s2_ids = tokens

        info = {
            "s1_shape": list(s1_ids.shape),
            "s2_shape": list(s2_ids.shape),
            "s1_unique": int(s1_ids.unique().numel()),
            "s2_unique": int(s2_ids.unique().numel()),
            "sequence_length": prices.shape[0],
        }
        logger.debug(f"Token statistics: {info}")

        return {
            "s1_ids": s1_ids,
            "s2_ids": s2_ids,
            "prices": prices,
            "timestamps": timestamps,
            "info": info,
        }
