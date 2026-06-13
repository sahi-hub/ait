from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class LiveCandle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    symbol: str = "XAUUSD"
    timeframe: str = "M5"

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": round(self.open, 5),
            "high": round(self.high, 5),
            "low": round(self.low, 5),
            "close": round(self.close, 5),
            "volume": int(self.volume),
            "symbol": self.symbol,
            "timeframe": self.timeframe,
        }


class LiveDataAdapter(ABC):
    @abstractmethod
    async def connect(self):
        ...

    @abstractmethod
    async def disconnect(self):
        ...

    @abstractmethod
    async def fetch_recent_candles(self, count: int = 1000) -> list[LiveCandle]:
        ...

    @abstractmethod
    async def poll_new_candle(self) -> LiveCandle | None:
        ...

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...


class MockMT5Adapter(LiveDataAdapter):
    def __init__(self, symbol: str = "XAUUSD", timeframe: str = "M5"):
        self._symbol = symbol
        self._timeframe = timeframe
        self._connected = False
        self._last_price = 2000.0
        self._last_timestamp: datetime | None = None

    async def connect(self):
        self._connected = True

    async def disconnect(self):
        self._connected = False

    async def fetch_recent_candles(self, count: int = 1000) -> list[LiveCandle]:
        import numpy as np
        from datetime import timedelta

        base = datetime.now().replace(second=0, microsecond=0)
        if base.minute % 5 != 0:
            base -= timedelta(minutes=base.minute % 5)

        np.random.seed(42)
        prices = self._last_price + np.cumsum(np.random.randn(count) * 0.3)
        candles = []
        for i in range(count):
            ts = base - timedelta(minutes=5 * (count - 1 - i))
            o = float(prices[i])
            h = o + abs(np.random.randn() * 2)
            l = o - abs(np.random.randn() * 2)
            c = o + np.random.randn() * 0.5
            v = float(np.random.randint(100, 5000))
            candles.append(LiveCandle(ts, o, h, l, c, v, self._symbol, self._timeframe))
            self._last_price = c

        self._last_timestamp = candles[-1].timestamp if candles else base
        return candles

    async def poll_new_candle(self) -> LiveCandle | None:
        import numpy as np
        from datetime import timedelta

        if self._last_timestamp is None:
            return None

        now = self._last_timestamp + timedelta(minutes=5)

        delta = np.random.randn() * 0.5
        self._last_price += delta
        o = self._last_price
        h = o + abs(np.random.randn() * 1.5)
        l = o - abs(np.random.randn() * 1.5)
        c = o + np.random.randn() * 0.3
        v = float(np.random.randint(100, 5000))

        candle = LiveCandle(now, o, h, l, c, v, self._symbol, self._timeframe)
        self._last_timestamp = now
        return candle

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def name(self) -> str:
        return f"mock_mt5_{self._symbol}"
