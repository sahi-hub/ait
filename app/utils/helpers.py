import uuid
from datetime import datetime, timezone
from typing import Optional


def generate_id(prefix: str = "pred") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def round_floats(obj, decimals: int = 6):
    if isinstance(obj, float):
        return round(obj, decimals)
    if isinstance(obj, list):
        return [round_floats(x, decimals) for x in obj]
    if isinstance(obj, dict):
        return {k: round_floats(v, decimals) for k, v in obj.items()}
    return obj


def validate_ohlcv(df) -> Optional[str]:
    required = {"timestamp", "open", "high", "low", "close", "volume"}
    missing = required - set(df.columns)
    if missing:
        return f"Missing columns: {missing}"
    if df["timestamp"].isna().any():
        return "NaN values in timestamp column"
    if (df[["open", "high", "low", "close"]] <= 0).any().any():
        return "Non-positive values in price columns"
    return None
