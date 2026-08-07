# Nyaya Setu (Bridge to Justice)

A privacy-focused multilingual legal-document understanding assistant that explains uploaded Indian legal documents, retrieves relevant legal context, highlights critical facts, supports document-grounded Q&A, voice interaction, and verifies user understanding.

**Built for 100% offline, local-first execution.**

---

## 🏗️ System Architecture
The system is divided into a React frontend and a FastAPI Python backend, communicating via REST.
- **Frontend**: React (Vite), React Router, Lucide Icons, and Vanilla CSS for a clean, responsive layout.
- **Backend**: FastAPI
  - **Extraction**: PyMuPDF for text, `easyocr` as a computer vision fallback for scanned PDFs.
  - **Analysis & NLP**: Llama.cpp / Ollama running local open-weights LLMs for extraction and summarization.
  - **Retrieval-Augmented Generation (RAG)**: `sentence-transformers` for embeddings, and `ChromaDB` for vector storage and semantic search.
  - **Translation**: Meta's `NLLB-200` via HuggingFace `transformers`.
  - **Voice (TTS & STT)**: `edge-tts` for voice synthesis and `faster-whisper` for speech-to-text.

## 🚀 Installation & Setup

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment file:
   ```bash
   cp ../.env.example .env
   ```
5. Ensure `Ollama` is installed locally and the LLM model (e.g. `llama3`) is pulled:
   ```bash
   ollama pull llama3
   ```

### Frontend Setup
1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```

---

## 🏃 Run Commands (Presentation Day)

**Start the Backend (Terminal 1):**
```bash
cd backend
venv\Scripts\activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Start the Frontend Production Build (Terminal 2):**
```bash
cd frontend
npm run build
npm run preview
```
The app will be available at `http://localhost:4173`.

---

## 🧪 Testing
The system includes a comprehensive end-to-end evaluation suite (`evaluate_system.py`) that tests all 19 features of the system including RAG, Translation, Extraction, OCR, and Chat.

Run it via:
```bash
python evaluate_system.py
```
*Note: This will generate synthetic documents and heavily utilize your CPU to process them.*

---

## ⚖️ Legal Corpus Ingestion
To ingest new laws or legal contexts into the ChromaDB vector database:
1. Place the legal markdown or text files in `backend/data/corpus/`.
2. The RAG pipeline will automatically chunk and embed the files using `sentence-transformers` upon initialization.

---

## ⚠️ Known Limitations
- **OCR Accuracy**: 100 dpi scans or very complex tables might reduce OCR accuracy for the free `easyocr` model.
- **Translation Speed**: NLLB-200 translation runs on CPU and takes about 2-3 seconds per large paragraph.
- **Retrieval Completeness**: Simple keyword embedding mapping occasionally drops very nuanced phrasing (could be improved by swapping out `all-MiniLM-L6-v2` for a larger model).
- **Disclaimer**: This tool is for educational/demo purposes and does not replace qualified legal counsel.

---
*Developed as part of a 4th-year B.Tech Major Project.*