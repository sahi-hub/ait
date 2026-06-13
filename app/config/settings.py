from pathlib import Path
import yaml
from typing import Optional
from .config import RootConfig

_CONFIG_PATH = Path("configs/config.yaml")


def load_config(path: Optional[Path] = None) -> RootConfig:
    path = path or _CONFIG_PATH
    if not path.exists():
        return RootConfig()

    with open(path) as f:
        raw = yaml.safe_load(f)

    return RootConfig(**raw)


config = load_config()
