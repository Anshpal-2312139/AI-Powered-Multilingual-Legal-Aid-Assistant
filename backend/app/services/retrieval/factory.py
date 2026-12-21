"""
app.services.retrieval.factory
───────────────────────────────
Single entry point for obtaining a retriever instance.

Usage
─────
    from app.services.retrieval import get_retriever

    retriever = get_retriever()           # uses RETRIEVER_BACKEND env-var
    retriever = get_retriever("numpy")    # explicit fallback
    retriever = get_retriever("chroma")   # explicit primary

Fallback logic
──────────────
If the preferred backend is unavailable (empty corpus, ChromaDB not
initialised, etc.), the factory automatically tries the other backend.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.config import RETRIEVER_BACKEND
from app.services.retrieval.base import BaseRetriever

logger = logging.getLogger(__name__)


def get_retriever(
    prefer: Optional[str] = None,
    collection=None,         # injected collection (for testing)
    corpus_data: Optional[dict] = None,  # injected corpus (for NumpyRetriever testing)
) -> BaseRetriever:
    """
    Return the best available retriever.

    Parameters
    ----------
    prefer       : "chroma" | "numpy" | None (reads RETRIEVER_BACKEND env-var)
    collection   : pass-through to ChromaRetriever (testing only)
    corpus_data  : pass-through to NumpyRetriever (testing only)
    """
    backend = (prefer or RETRIEVER_BACKEND).lower()

    if backend == "chroma":
        return _try_chroma(collection) or _try_numpy(corpus_data)
    elif backend == "numpy":
        return _try_numpy(corpus_data) or _try_chroma(collection)
    elif backend == "tfidf":
        return _try_tfidf()
    else:
        logger.warning("Unknown backend '%s', defaulting to 'chroma'.", backend)
        return _try_chroma(collection) or _try_numpy(corpus_data)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _try_chroma(collection=None) -> Optional[BaseRetriever]:
    try:
        from app.services.retrieval.chroma import ChromaRetriever  # noqa: PLC0415
        r = ChromaRetriever(collection=collection)
        if r.is_available():
            logger.debug("Factory: using ChromaRetriever")
            return r
        logger.info("Factory: ChromaRetriever empty, trying fallback.")
    except Exception as exc:
        logger.warning("Factory: ChromaRetriever unavailable — %s", exc)
    return None


def _try_numpy(corpus_data: Optional[dict] = None) -> Optional[BaseRetriever]:
    try:
        from app.services.retrieval.numpy_ret import NumpyRetriever  # noqa: PLC0415
        r = NumpyRetriever(corpus_data=corpus_data)
        if r.is_available():
            logger.debug("Factory: using NumpyRetriever")
            return r
        logger.info("Factory: NumpyRetriever also empty — corpus not ingested.")
    except Exception as exc:
        logger.warning("Factory: NumpyRetriever unavailable — %s", exc)
    return None


def _try_tfidf() -> Optional[BaseRetriever]:
    try:
        from app.services.retrieval.tfidf import TfidfRetriever  # noqa: PLC0415
        r = TfidfRetriever()
        if r.is_available():
            logger.debug("Factory: using TfidfRetriever (lightweight fallback)")
            return r
        logger.info("Factory: TfidfRetriever empty — corpus file missing.")
    except Exception as exc:
        logger.warning("Factory: TfidfRetriever unavailable — %s", exc)
    return None
