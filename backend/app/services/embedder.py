"""
Embedder — wraps sentence-transformers for local embedding generation.

Model is loaded lazily on first call and cached for the process lifetime.
The model name is fully configurable via the EMBEDDING_MODEL env-var.

Default model: all-MiniLM-L6-v2
  • 384-dimensional vectors
  • ~80 MB on disk
  • Runs on CPU (no GPU required)
  • MIT licensed
  • State-of-the-art for semantic search benchmarks
  • Good English performance; swap to paraphrase-multilingual-MiniLM-L12-v2
    for Hindi/regional language support in later phases.
"""

from __future__ import annotations

import logging
from typing import List

logger = logging.getLogger(__name__)

# Lazy reference — populated on first call to embed()
_model = None
_loaded_model_name: str | None = None


def _get_model(model_name: str):
    """Load (or reuse) the sentence-transformers model."""
    global _model, _loaded_model_name
    if _model is None or _loaded_model_name != model_name:
        logger.info("Loading embedding model: %s", model_name)
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
        _model = SentenceTransformer(model_name)
        _loaded_model_name = model_name
        logger.info("Model loaded successfully.")
    return _model


def embed(texts: List[str], model_name: str | None = None) -> List[List[float]]:
    """
    Generate embeddings for a list of text strings.

    Parameters
    ----------
    texts       : List of strings to embed.
    model_name  : Override the default model (reads EMBEDDING_MODEL env-var if None).

    Returns
    -------
    List of float vectors, one per input string.
    """
    from app.config import EMBEDDING_MODEL  # noqa: PLC0415
    name = model_name or EMBEDDING_MODEL
    model = _get_model(name)
    vectors = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return [v.tolist() for v in vectors]


def embed_single(text: str, model_name: str | None = None) -> List[float]:
    """Convenience wrapper for embedding a single string."""
    return embed([text], model_name)[0]
