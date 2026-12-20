#!/bin/sh
set -e

# Populate the local ChromaDB vector store on first startup if empty
if [ ! -f /app/data/chroma/chroma.sqlite3 ]; then
  echo "ChromaDB store not found — ingesting legal corpus..."
  python /app/scripts/ingest_corpus.py || echo "Warning: initial corpus ingestion failed; continuing with fallback."
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
