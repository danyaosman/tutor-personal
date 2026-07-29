import hashlib
import gc
import logging
import os

# Hugging Face tokenizers and PyTorch/OpenMP can otherwise create competing
# native thread pools inside a Windows background worker.  Keeping one native
# thread per worker avoids intermittent access-violation crashes while indexing.
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from django.conf import settings
from sentence_transformers import SentenceTransformer


logger = logging.getLogger(__name__)


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the configured embedding model cannot be loaded."""


class EmbeddingService:
    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            logger.info("Loading embedding model %s.", settings.EMBEDDING_MODEL)
            try:
                model_kwargs = {
                    "local_files_only": settings.EMBEDDING_LOCAL_ONLY,
                }
                if settings.EMBEDDING_MODEL_REVISION:
                    model_kwargs["revision"] = settings.EMBEDDING_MODEL_REVISION
                cls._model = SentenceTransformer(
                    settings.EMBEDDING_MODEL,
                    **model_kwargs,
                )
            except Exception as exc:
                mode = "local cache" if settings.EMBEDDING_LOCAL_ONLY else "configured source"
                raise EmbeddingUnavailableError(
                    f'Embedding model "{settings.EMBEDDING_MODEL}" is unavailable from the {mode}.'
                ) from exc
            logger.info("Embedding model loaded.")
        return cls._model

    @classmethod
    def release_model(cls):
        """Release the large local model between background jobs on MVP machines."""
        if cls._model is None:
            return
        cls._model = None
        gc.collect()

    @staticmethod
    def embed_text(text: str) -> list[float]:
        if not text.strip():
            return []

        if settings.TESTING:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            return [((digest[index % len(digest)] / 255) * 2) - 1 for index in range(1024)]

        model = EmbeddingService.get_model()
        return model.encode(text).tolist()

    @staticmethod
    def embed_chunks(chunks: list[str]) -> list[list[float]]:
        if not chunks:
            return []

        if settings.TESTING:
            return [EmbeddingService.embed_text(chunk) for chunk in chunks]

        model = EmbeddingService.get_model()
        return model.encode(chunks).tolist()

    @staticmethod
    def embed_query(question: str) -> list[float]:
        return EmbeddingService.embed_text(question)
