"""
Centralised application configuration.
Values are read from environment variables with sensible defaults.
"""

import os
from pathlib import Path

# Load .env if present (safe no-op if python-dotenv is unavailable)
try:
    from dotenv import load_dotenv
    _cfg_backend_dir = Path(__file__).resolve().parent.parent
    load_dotenv(_cfg_backend_dir / ".env")
    load_dotenv(_cfg_backend_dir.parent / ".env")
except ImportError:
    pass

# ── Directory layout ─────────────────────────────────────────────────────────
BACKEND_DIR: Path = Path(__file__).resolve().parent.parent   # …/backend/
DATA_DIR: Path = BACKEND_DIR / "data"
UPLOAD_DIR: Path = DATA_DIR / "uploads"
CHROMA_DIR: Path = DATA_DIR / "chroma"
LEGAL_SOURCES_DIR: Path = DATA_DIR / "legal_sources"
REGISTRY_PATH: Path = LEGAL_SOURCES_DIR / "registry.yaml"
EXTRACTIONS_DIR: Path = DATA_DIR / "extractions"   # Phase 2: saved extraction JSON

# ── Embedding model ───────────────────────────────────────────────────────────
# Change EMBEDDING_MODEL env-var to swap models without touching code.
# Recommended alternatives:
#   "paraphrase-multilingual-MiniLM-L12-v2"  — better Hindi/regional support
#   "multi-qa-MiniLM-L6-cos-v1"              — optimised for QA retrieval
EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# ── ChromaDB ──────────────────────────────────────────────────────────────────
CHROMA_COLLECTION: str = os.getenv("CHROMA_COLLECTION", "legal_corpus")

# ── Chunking ─────────────────────────────────────────────────────────────────
# Maximum characters per chunk before a long section is further split.
MAX_CHUNK_CHARS: int = int(os.getenv("MAX_CHUNK_CHARS", "1500"))
# Overlap in characters when a section must be split
CHUNK_OVERLAP_CHARS: int = int(os.getenv("CHUNK_OVERLAP_CHARS", "150"))

# ── Phase 2: PDF Extraction ───────────────────────────────────────────────────
# Pages with fewer chars than this are considered "no text" (likely scanned)
MIN_TEXT_CHARS_PER_PAGE: int = int(os.getenv("MIN_TEXT_CHARS_PER_PAGE", "50"))
# Max chars per document chunk (within a single page)
EXTRACTION_CHUNK_SIZE: int = int(os.getenv("EXTRACTION_CHUNK_SIZE", "1000"))

# ── Retrieval ─────────────────────────────────────────────────────────────────
# Number of chunks returned by default per query
DEFAULT_TOP_K: int = int(os.getenv("DEFAULT_TOP_K", "5"))
# "chroma" uses ChromaDB HNSW index; "numpy" uses in-memory cosine fallback
RETRIEVER_BACKEND: str = os.getenv("RETRIEVER_BACKEND", "chroma")

# ── Iterative Retrieval Correction ────────────────────────────────────────────
# Minimum cosine similarity score for a chunk to count as relevant evidence
RETRIEVAL_RELEVANCE_THRESHOLD: float = float(os.getenv("RETRIEVAL_RELEVANCE_THRESHOLD", "0.32"))
# Minimum number of relevant chunks required before skipping corrective retry
RETRIEVAL_MIN_RELEVANT_CHUNKS: int = int(os.getenv("RETRIEVAL_MIN_RELEVANT_CHUNKS", "1"))
# Hard cap on corrective retrieval attempts to avoid loops and latency spikes
RETRIEVAL_MAX_CORRECTION_ATTEMPTS: int = int(os.getenv("RETRIEVAL_MAX_CORRECTION_ATTEMPTS", "1"))
# Jaccard word-overlap threshold above which a chunk is treated as redundant
RETRIEVAL_REDUNDANCY_THRESHOLD: float = float(os.getenv("RETRIEVAL_REDUNDANCY_THRESHOLD", "0.85"))

# ── API ───────────────────────────────────────────────────────────────────────
MAX_FILE_SIZE_BYTES: int = int(os.getenv("MAX_FILE_SIZE_BYTES", str(10 * 1024 * 1024)))
ALLOWED_EXTENSIONS: set[str] = {".pdf"}
ALLOWED_MIME_TYPES: set[str] = {"application/pdf"}

# ── Phase 5: LLM Configuration ────────────────────────────────────────────────
# Provider: "ollama" (default, 100% local), "gemini", or "groq" (cloud-free mode)
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
# Local Ollama instance URL (defaults to standard local port)
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
# The LLM model to use. 'llama3.2' or 'mistral' are good standard choices.
LLM_MODEL: str = os.getenv("LLM_MODEL", "llama3.2")
# Optional free-tier cloud LLM settings (used only when LLM_PROVIDER=gemini|groq)
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
# How many times to retry if the LLM returns invalid JSON or fails validation
LLM_RETRY_ATTEMPTS: int = int(os.getenv("LLM_RETRY_ATTEMPTS", "2"))
