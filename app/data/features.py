import pandas as pd
import numpy as np
from typing import Optional
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeatureEngineer:
    def __init__(
        self,
        compute_returns: bool = True,
        compute_atr: bool = True,
        compute_volatility: bool = True,
        compute_wick_ratios: bool = True,
        compute_sessions: bool = True,
        atr_period: int = 14,
        volatility_window: int = 20,
    ):
        self.compute_returns = compute_returns
        self.compute_atr = compute_atr
        self.compute_volatility = compute_volatility
        self.compute_wick_ratios = compute_wick_ratios
        self.compute_sessions = compute_sessions
        self.atr_period = atr_period
        self.volatility_window = volatility_window

    def _add_body_size(self, df: pd.DataFrame) -> pd.DataFrame:
        df["body_size"] = abs(df["close"] - df["open"])
        df["body_pct"] = df["body_size"] / df["open"] * 100
        return df

    def _add_wick_ratios(self, df: pd.DataFrame) -> pd.DataFrame:
        candle_range = df["high"] - df["low"]
        candle_range = candle_range.replace(0, np.nan)
        body = abs(df["close"] - df["open"])
        df["upper_wick"] = df["high"] - df[["open", "close"]].max(axis=1)
        df["lower_wick"] = df[["open", "close"]].min(axis=1) - df["low"]
        df["upper_wick_ratio"] = df["upper_wick"] / candle_range
        df["lower_wick_ratio"] = df["lower_wick"] / candle_range
        df["candle_range"] = candle_range
        return df.fillna(0)

    def _add_returns(self, df: pd.DataFrame) -> pd.DataFrame:
        df["return"] = df["close"].pct_change()
        df["log_return"] = np.log(df["close"] / df["close"].shift(1))
        df["return_abs"] = df["return"].abs()
        return df

    def _add_atr(self, df: pd.DataFrame) -> pd.DataFrame:
        high_low = df["high"] - df["low"]
        high_close = abs(df["high"] - df["close"].shift(1))
        low_close = abs(df["low"] - df["close"].shift(1))
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df["atr"] = tr.rolling(window=self.atr_period).mean()
        df["atr_pct"] = df["atr"] / df["close"] * 100
        return df

    def _add_volatility(self, df: pd.DataFrame) -> pd.DataFrame:
        df["volatility"] = (
            df["return"]
            .rolling(window=self.volatility_window)
            .std()
        )
        df["volatility_pct"] = df["volatility"] * 100
        return df

    def _add_sessions(self, df: pd.DataFrame) -> pd.DataFrame:
        hour = df["timestamp"].dt.hour
        conditions = [
            (hour >= 0) & (hour < 8),
            (hour >= 8) & (hour < 16),
            (hour >= 16) | (hour < 0),
        ]
        choices = [0, 1, 2]
        df["session"] = np.select(conditions, choices, default=-1)
        session_names = {0: "asian", 1: "london", 2: "new_york"}
        df["session_name"] = df["session"].map(session_names)
        return df

    def add_sma(self, df: pd.DataFrame, windows: list[int] = [20, 50, 200]) -> pd.DataFrame:
        for w in windows:
            df[f"sma_{w}"] = df["close"].rolling(window=w).mean()
            df[f"close_sma_{w}_ratio"] = df["close"] / df[f"sma_{w}"]
        return df

    def add_ema(self, df: pd.DataFrame, windows: list[int] = [12, 26]) -> pd.DataFrame:
        for w in windows:
            df[f"ema_{w}"] = df["close"].ewm(span=w, adjust=False).mean()
        return df

    def add_rsi(self, df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        delta = df["close"].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        df["rsi"] = 100 - (100 / (1 + rs))
        return df.fillna(50)

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        if self.compute_returns:
            df = self._add_returns(df)
        if self.compute_atr:
            df = self._add_atr(df)
        if self.compute_volatility:
            df = self._add_volatility(df)
        if self.compute_wick_ratios:
            df = self._add_body_size(df)
            df = self._add_wick_ratios(df)
        if self.compute_sessions:
            df = self._add_sessions(df)

        df = self.add_sma(df)
        df = self.add_ema(df)
        df = self.add_rsi(df)

        logger.info(f"Feature engineering complete: {len(df)} rows, {len(df.columns)} columns")
        return df

    def get_feature_names(self) -> list[str]:
        base = ["open", "high", "low", "close", "volume"]
        derived = [
            "body_size", "body_pct", "upper_wick", "lower_wick",
            "upper_wick_ratio", "lower_wick_ratio", "candle_range",
            "return", "log_return", "return_abs",
            "atr", "atr_pct",
            "volatility", "volatility_pct",
            "session",
            "sma_20", "sma_50", "sma_200",
            "close_sma_20_ratio", "close_sma_50_ratio", "close_sma_200_ratio",
            "ema_12", "ema_26",
            "rsi",
        ]
        result = base[:]
        if self.compute_returns:
            result.extend(["return", "log_return", "return_abs"])
        if self.compute_atr:
            result.extend(["atr", "atr_pct"])
        if self.compute_volatility:
            result.extend(["volatility", "volatility_pct"])
        if self.compute_wick_ratios:
            result.extend(["body_size", "body_pct", "upper_wick", "lower_wick",
                          "upper_wick_ratio", "lower_wick_ratio", "candle_range"])
        if self.compute_sessions:
            result.append("session")
        result.extend(["sma_20", "sma_50", "sma_200",
                       "close_sma_20_ratio", "close_sma_50_ratio", "close_sma_200_ratio",
                       "ema_12", "ema_26", "rsi"])
        return result
