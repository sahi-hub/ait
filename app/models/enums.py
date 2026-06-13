from enum import Enum


class MarketSession(str, Enum):
    ASIAN = "asian"
    LONDON = "london"
    NEW_YORK = "new_york"
    CLOSED = "closed"


class Timeframe(str, Enum):
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"


class PredictionMode(str, Enum):
    DETERMINISTIC = "deterministic"
    STOCHASTIC = "stochastic"
    MONTE_CARLO = "monte_carlo"


class DataStatus(str, Enum):
    RAW = "raw"
    VALIDATED = "validated"
    PROCESSED = "processed"
    FEATURIZED = "featurized"
    READY = "ready"
