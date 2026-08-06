# AI-Powered Multilingual Legal Aid Assistant

A privacy-focused multilingual legal-document understanding assistant that explains uploaded Indian legal documents, retrieves relevant legal context, highlights critical facts, supports document-grounded Q&A, voice interaction and verifies user understanding.

## Phase 0: Project Foundation

This repository establishes the initial project structure (M0). 
It contains placeholders and scaffolding for the React frontend and FastAPI backend.

### Project Structure
- `frontend/`: React application (UI)
- `backend/`: FastAPI application (API)
- `backend/data/`: Data storage (legal sources, ChromaDB)
- `backend/tests/`: Backend test suite
- `backend/scripts/`: Helper scripts for ingestion and evaluation

### Backend Setup (FastAPI)

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment file and adjust if necessary:
   ```bash
   cp ../.env.example .env
   ```
5. Run the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   The backend health endpoint is available at `http://127.0.0.1:8000/health`.

### Frontend Setup (React)

*Note: You need Node.js installed to run the frontend.*

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```
   The frontend app will be available at `http://localhost:5173`.

### License
This project is for academic/demo purposes as part of a 4th-year B.Tech Major Project.
