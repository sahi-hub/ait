from pathlib import Path
import json
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional
from app.config.settings import config
from app.core.logging import get_logger

logger = get_logger(__name__)


class PredictionStorage:
    def __init__(self, base_path: str = "outputs/predictions"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save_json(
        self,
        prediction_id: str,
        data: dict,
    ) -> Path:
        path = self.base_path / f"{prediction_id}.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        logger.info(f"Saved JSON: {path}")
        return path

    def save_parquet(
        self,
        prediction_id: str,
        timestamps: list[datetime],
        prices: list[list[float]],
        metadata: dict,
    ) -> Path:
        records = []
        for i, ts in enumerate(timestamps):
            records.append({
                "timestamp": ts,
                "prediction_id": prediction_id,
                **{f"price_{j}": prices[i][j] for j in range(len(prices[i]))},
                **metadata,
            })
        df = pd.DataFrame(records)
        path = self.base_path / f"{prediction_id}.parquet"
        df.to_parquet(path, index=False)
        logger.info(f"Saved Parquet: {path}")
        return path

    def load(self, prediction_id: str) -> Optional[dict]:
        json_path = self.base_path / f"{prediction_id}.json"
        if json_path.exists():
            with open(json_path) as f:
                return json.load(f)
        parquet_path = self.base_path / f"{prediction_id}.parquet"
        if parquet_path.exists():
            df = pd.read_parquet(parquet_path)
            return df.to_dict(orient="records")
        logger.warning(f"Prediction {prediction_id} not found")
        return None

    def list_predictions(self) -> list[str]:
        files = list(self.base_path.glob("*.json")) + list(self.base_path.glob("*.parquet"))
        ids = set()
        for f in files:
            ids.add(f.stem)
        return sorted(ids)


class MetricsStorage:
    def __init__(self, base_path: str = "outputs/metrics"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save(self, metrics: dict, name: str = "metrics") -> Path:
        path = self.base_path / f"{name}.json"
        with open(path, "w") as f:
            json.dump(metrics, f, indent=2, default=str)
        logger.info(f"Saved metrics: {path}")
        return path

    def load_all(self) -> list[dict]:
        results = []
        for path in sorted(self.base_path.glob("*.json"), reverse=True)[:20]:
            with open(path) as f:
                try:
                    data = json.load(f)
                    data["_file"] = path.name
                    results.append(data)
                except json.JSONDecodeError:
                    continue
        return results
