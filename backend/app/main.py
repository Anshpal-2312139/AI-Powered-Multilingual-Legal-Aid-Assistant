import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import documents, analysis, translation
from app.api.endpoints import assistant, quiz, voice, lawyer, benchmark

app = FastAPI(
    title="Nyaya Setu — Legal Aid Assistant API",
    description="Backend for the privacy-first multilingual AI legal aid assistant",
    version="0.2.0",
)

# Configure CORS from env (comma-separated) with sensible local dev defaults.
_raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
)
_allow_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials="*" not in _allow_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Routers ---
app.include_router(documents.router)
app.include_router(analysis.router)
app.include_router(translation.router)
app.include_router(assistant.router, prefix="/api")
app.include_router(quiz.router, prefix="/api/quiz", tags=["Quiz"])
app.include_router(voice.router, prefix="/api")
app.include_router(lawyer.router, prefix="/api/lawyer-questions", tags=["Lawyer"])
app.include_router(benchmark.router, prefix="/api")

@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
