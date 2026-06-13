from pathlib import Path
from typing import Optional
import torch
from huggingface_hub import snapshot_download
from app.core.logging import get_logger

logger = get_logger(__name__)

MODEL_HUB_IDS = {
    "kronos-base": "NeoQuasar/Kronos-base",
    "kronos-tokenizer-base": "NeoQuasar/Kronos-Tokenizer-base",
}

DEFAULT_MODEL_DIR = Path("models/kronos")


class ModelManager:
    def __init__(self, base_dir: str = "models/kronos"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def download(self, hub_id: str, local_dir: Optional[str] = None) -> Path:
        target = Path(local_dir) if local_dir else self.base_dir / hub_id.split("/")[-1]
        target.mkdir(parents=True, exist_ok=True)

        if self._is_cached(target):
            logger.info(f"Model already cached at {target}")
            return target

        logger.info(f"Downloading {hub_id} to {target}")
        snapshot_download(
            repo_id=hub_id,
            local_dir=str(target),
            local_dir_use_symlinks=False,
            resume_download=True,
            ignore_patterns=["*.h5", "*.ot", "*.msgpack"],
        )
        logger.info(f"Download complete: {target}")
        return target

    def download_all(self) -> dict[str, Path]:
        paths = {}
        for name, hub_id in MODEL_HUB_IDS.items():
            path = self.download(hub_id)
            paths[name] = path
        return paths

    def _is_cached(self, directory: Path) -> bool:
        if not directory.exists():
            return False
        safetensors = list(directory.glob("*.safetensors"))
        config_json = directory / "config.json"
        return len(safetensors) > 0 and config_json.exists()

    def get_model_path(self, name: str = "kronos-base") -> Path:
        hub_id = MODEL_HUB_IDS.get(name)
        if hub_id is None:
            raise ValueError(f"Unknown model: {name}. Available: {list(MODEL_HUB_IDS.keys())}")
        local = self.base_dir / hub_id.split("/")[-1]
        if self._is_cached(local):
            return local
        return self.download(hub_id)

    def get_tokenizer_path(self, name: str = "kronos-tokenizer-base") -> Path:
        hub_id = MODEL_HUB_IDS.get(name)
        if hub_id is None:
            raise ValueError(f"Unknown tokenizer: {name}. Available: {list(MODEL_HUB_IDS.keys())}")
        local = self.base_dir / hub_id.split("/")[-1]
        if self._is_cached(local):
            return local
        return self.download(hub_id)

    def cache_status(self) -> dict:
        status = {}
        for name, hub_id in MODEL_HUB_IDS.items():
            local = self.base_dir / hub_id.split("/")[-1]
            status[name] = {
                "hub_id": hub_id,
                "cached": self._is_cached(local),
                "path": str(local),
            }
        return status


def ensure_models_downloaded(base_dir: str = "models/kronos") -> dict[str, Path]:
    manager = ModelManager(base_dir)
    return manager.download_all()
