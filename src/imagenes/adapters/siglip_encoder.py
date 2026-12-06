"""SiglipEncoder: the Encoder with SigLIP 2 (config.MODEL), loaded once and kept (safe between threads). torch,
transformers and pillow come with the `images` extra and are imported here, when they are needed, so that the server
starts without them. The model is read from `.cache/imagenes` without network; the first time it is downloaded there.

SigLIP reads texts lowercased and padded to TEXT_TOKENS tokens (as it was trained) and pictures in RGB at its size
(its processor resizes them). Its vectors are normalized here: the cosine data computes is their dot product.
Any failure to load or run the model is the machine's (UpstreamDown); a picture pillow can't open is its own
(ImageError)."""

import io
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from imagenes.config import EMBEDDING_BATCH, MODEL, MODEL_CACHE, TEXT_TOKENS
from imagenes.models import ImageError, UpstreamDown

type Loaded = Any  # an object of transformers, torch or pillow (untyped from here)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
MISSING = "torch, transformers and pillow are not installed (uv sync --extra images)"
_MACHINE = (ImportError, OSError, ValueError, RuntimeError, MemoryError)  # what transformers and torch raise


def pretrained(kind: Loaded, name: str, cache: str) -> Loaded:
    """From `cache` without network; downloaded there the first time."""
    try:
        return kind.from_pretrained(name, cache_dir=cache, local_files_only=True)
    except OSError:
        return kind.from_pretrained(name, cache_dir=cache)


@dataclass(frozen=True)
class _Model:
    torch: Loaded
    processor: Loaded
    model: Loaded


class SiglipEncoder:
    def __init__(self, model: str = MODEL, cache: str | None = None, batch: int = EMBEDDING_BATCH) -> None:
        self._name = model
        self._cache = cache or str(_PROJECT_ROOT / MODEL_CACHE)
        self._batch = batch
        self._lock = threading.Lock()  # one forward pass at a time: torch already uses every core
        self._loaded: _Model | None = None

    def available(self) -> bool:
        return all(find_spec(name) is not None for name in ("torch", "transformers", "PIL"))

    def cached(self) -> bool:
        """Whether the model is already in its cache (nothing is loaded nor downloaded)."""
        if find_spec("huggingface_hub") is None:
            return False
        hub = import_module("huggingface_hub")
        found = hub.try_to_load_from_cache(self._name, "model.safetensors", cache_dir=self._cache)
        return isinstance(found, str)

    def _model(self) -> _Model:
        if self._loaded is None:
            if not self.available():
                raise UpstreamDown(MISSING)
            try:
                transformers = import_module("transformers")
                processor = pretrained(transformers.AutoProcessor, self._name, self._cache)
                model = pretrained(transformers.AutoModel, self._name, self._cache)
                model.eval()
                self._loaded = _Model(import_module("torch"), processor, model)
            except _MACHINE as error:
                raise UpstreamDown(f"the model {self._name} can't be loaded: {error}") from error
        return self._loaded

    def _normalized(self, loaded: _Model, output: Loaded) -> list[list[float]]:
        """transformers 5 answers the features inside an output (pooler_output); before, as a tensor."""
        features = getattr(output, "pooler_output", output)
        normalized: list[list[float]] = loaded.torch.nn.functional.normalize(features, dim=-1).tolist()
        return normalized

    @staticmethod
    def _open(content: bytes) -> Loaded:
        pil = import_module("PIL.Image")
        unreadable = (pil.UnidentifiedImageError, OSError, ValueError, getattr(pil, "DecompressionBombError", OSError))
        try:
            with pil.open(io.BytesIO(content)) as picture:
                picture.load()
                return picture.convert("RGB")
        except unreadable as error:
            raise ImageError(f"it isn't a picture the model can read: {error}") from error

    def images(self, contents: Sequence[bytes]) -> list[list[float]]:
        if not self.available():
            raise UpstreamDown(MISSING)
        pictures = [self._open(content) for content in contents]
        found: list[list[float]] = []
        with self._lock:
            loaded = self._model()
            try:
                for start in range(0, len(pictures), self._batch):
                    inputs = loaded.processor(images=pictures[start : start + self._batch], return_tensors="pt")
                    with loaded.torch.no_grad():
                        found += self._normalized(loaded, loaded.model.get_image_features(**inputs))
            except _MACHINE as error:
                raise UpstreamDown(f"the model {self._name} failed: {error}") from error
        return found

    def texts(self, texts: Sequence[str]) -> list[list[float]]:
        found: list[list[float]] = []
        with self._lock:
            loaded = self._model()
            try:
                for start in range(0, len(texts), self._batch):
                    inputs = loaded.processor(
                        text=[text.lower() for text in texts[start : start + self._batch]],
                        padding="max_length",
                        max_length=TEXT_TOKENS,
                        truncation=True,
                        return_tensors="pt",
                    )
                    with loaded.torch.no_grad():
                        found += self._normalized(loaded, loaded.model.get_text_features(**inputs))
            except _MACHINE as error:
                raise UpstreamDown(f"the model {self._name} failed: {error}") from error
        return found
