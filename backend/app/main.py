from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import documents, analysis, translation
from app.api.endpoints import assistant, quiz, voice, lawyer, benchmark

app = FastAPI(
    title="Legal Aid Assistant API",
    description="Backend for the AI-powered legal assistant",
    version="0.1.0",
)

# Configure CORS for frontend-backend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For development. In production, restrict to frontend URL
    allow_credentials=True,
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
