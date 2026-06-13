from pathlib import Path
from typing import Optional
import torch
from app.config.settings import config
from app.core.logging import get_logger
from app.inference.manager import ModelManager
from app.models.kronos import Kronos, KronosTokenizer

logger = get_logger(__name__)


class KronosInferenceModel:
    def __init__(self, cfg=None):
        self.cfg = cfg or config
        self.device = self._resolve_device()
        self.dtype = self._resolve_dtype()
        self.model: Optional[Kronos] = None
        self.tokenizer: Optional[KronosTokenizer] = None
        self._loaded = False

    def _resolve_device(self) -> str:
        if self.cfg.model.device == "auto":
            if torch.cuda.is_available():
                return "cuda:0"
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                return "mps"
            return "cpu"
        if self.cfg.model.device == "cuda" or self.cfg.model.device == "cuda:0":
            if torch.cuda.is_available():
                return "cuda:0"
            logger.warning("CUDA requested but not available, falling back to CPU")
            return "cpu"
        return self.cfg.model.device

    def _resolve_dtype(self) -> torch.dtype:
        mapping = {
            "float16": torch.float16,
            "float32": torch.float32,
            "bfloat16": torch.bfloat16,
        }
        requested = mapping.get(self.cfg.model.dtype, torch.float16)
        if self.device.startswith("cpu") and requested in (torch.float16, torch.bfloat16):
            logger.warning(f"{requested} not supported on CPU, using float32")
            return torch.float32
        return requested

    def load(self) -> "KronosInferenceModel":
        logger.info("Loading Kronos model and tokenizer from Hugging Face")

        manager = ModelManager(self.cfg.model.path)

        try:
            model_path = manager.get_model_path("kronos-base")
            tokenizer_path = manager.get_tokenizer_path("kronos-tokenizer-base")

            logger.info(f"Loading tokenizer from {tokenizer_path}")
            self.tokenizer = KronosTokenizer.from_pretrained(str(tokenizer_path))
            self.tokenizer = self.tokenizer.to(self.device, dtype=self.dtype)

            logger.info(f"Loading model from {model_path}")
            self.model = Kronos.from_pretrained(str(model_path))
            self.model = self.model.to(self.device, dtype=self.dtype)
            self.model.eval()

            self._loaded = True
            gpu_mem = self.gpu_memory_used
            mem_str = f", GPU memory: {gpu_mem:.2f}GB" if gpu_mem else ""
            logger.info(f"Kronos loaded on {self.device}{mem_str}")

        except Exception as e:
            logger.error(f"Failed to load Kronos: {e}", exc_info=True)
            raise

        return self

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def gpu_memory_used(self) -> Optional[float]:
        if self.device.startswith("cuda") and torch.cuda.is_available():
            return torch.cuda.memory_allocated() / (1024**3)
        return None

    def unload(self):
        self.model = None
        self.tokenizer = None
        self._loaded = False
        if self.device.startswith("cuda"):
            torch.cuda.empty_cache()
        logger.info("Kronos model unloaded")


def load_kronos(cfg=None) -> KronosInferenceModel:
    km = KronosInferenceModel(cfg)
    return km.load()
