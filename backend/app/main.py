from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import documents, analysis, translation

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

@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
