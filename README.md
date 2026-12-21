# Nyaya Setu — Bridge to Justice

A privacy-first multilingual legal-aid assistant that explains uploaded Indian legal documents, flags risky clauses with verbatim evidence, verifies retrieved legal context using **Iterative Retrieval Correction**, lets users hold a **continuous multilingual AI chat** right from the Home page, and includes a built-in **Legal RAG Benchmarking** dashboard.

Designed for local-first execution with **Ollama**, **ChromaDB** (with NumPy fallback), **FastAPI**, and **React (Vite)**.

---

## Key Features

- **Editorial Multilingual UI:** Warm beige, espresso, and bronze design system across all pages (`Home`, `Upload`, `Results`, `Benchmark`), with local legal photography stored in `frontend/public/images/` (works offline).
- **Continuous Multilingual AI Legal Chat (`/`)**:
  - Ask any legal problem directly from the Home page in **English, Hinglish, Hindi (Devanagari), Tamil, Telugu, Bengali, Marathi**, and more — and keep asking follow-up questions in the same thread.
  - Powered by Ollama's native `/api/chat` endpoint with deterministic script detection in `Auto` mode and IME-safe `Enter`-to-send.
  - Keeps conversation history in memory only (cleared on **New Chat** or refresh).
- **Document Extraction & Structured Analysis (`/upload` → `/results/:id`)**:
  - Extracts text from PDFs via PyMuPDF (`pymupdf`) with optional `easyocr` fallback for scanned PDFs.
  - Uses Ollama **native JSON Schema structured decoding** so small local models (like `llama3.2`) reliably output valid Pydantic schemas (`document_type`, summary, parties, dates, amounts, obligations, terms, and RAG-grounded laws).
- **Explainable Legal Risk Analysis** *(Results Dashboard)*:
  - Flags potentially risky, one-sided, ambiguous, or missing clauses (`High` / `Medium` / `Low`) with plain-language explanations, **exact quoted evidence**, optional page numbers, suggested checks, and a **View in Document** button to jump straight to the quote.
- **Iterative Retrieval Correction** *(RAG Pipeline)*:
  - Evaluates retrieved passages against a configurable relevance threshold, deduplicates and removes redundant chunks, runs at most **1 bounded corrective retry** with a refined query when evidence is weak, and honestly flags `insufficient_evidence` instead of citing unrelated passages.
  - Works identically over both **ChromaDB** and the **NumPy** fallback retriever.
- **Legal RAG Benchmarking (`/benchmark`)**:
  - Compares **Baseline** retrieval vs. **Iterative Retrieval Correction** across 8 curated Indian legal queries and 2 out-of-scope negative controls (`Hit@K`, `Precision@K`, `MRR`, and `Out-of-Scope Rejection Rate`).
  - Exposes `GET /api/benchmark/latest` and `POST /api/benchmark/run?backend=chroma|numpy&top_k=3`.
- **Interactive Document Workspace:** Side-by-side **Document Viewer**, **AI Assistant** (`Ask`, `Guide`, `Show`), **Check Understanding Quiz**, **Questions for a Lawyer**, **NLLB-200 Translation**, and **Voice** (STT/TTS).

---

## System Architecture

- **Frontend:** React 18 (Vite), React Router, Lucide Icons, Vanilla CSS with centralized design tokens (`frontend/src/styles/index.css`).
- **Backend:** FastAPI (`backend/app/main.py`)
  - **Extraction:** `pymupdf` (primary), optional `easyocr` (scanned PDF fallback)
  - **LLM & Structured Outputs:** Local Ollama (`/api/generate` with JSON Schema `format` + `/api/chat` for multi-turn chat)
  - **RAG & Benchmarking:** `sentence-transformers` (`all-MiniLM-L6-v2` default), `ChromaDB` + NumPy fallback, `corrective.py`, `benchmark_service.py`
  - **Translation:** Meta `NLLB-200` via HuggingFace `transformers`
  - **Voice:** `faster-whisper` (STT) + `edge-tts` / `gTTS` (TTS)

---

## Setup & Local Installation

### Prerequisites
- Python 3.11+ (tested on Python 3.13)
- Node.js 18+ and npm
- [Ollama](https://ollama.com/) installed locally

### 1. Pull a Local LLM
```bash
ollama pull llama3.2
```
*(Recommended for 4 GB+ GPUs. `llama3` also works if you have more VRAM — set `LLM_MODEL=llama3`.)*

### 2. Backend Setup
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
cp ../.env.example .env

# Populate the local ChromaDB vector store (synthetic dev corpus)
python scripts/ingest_corpus.py --reset
```

### 3. Frontend Setup
```bash
cd frontend
npm ci
```

---

## Running Locally

**Terminal 1 — Ollama (if not already running as a service):**
```bash
ollama serve
```

**Terminal 2 — Backend API:**
```bash
cd backend
venv\Scripts\activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
API docs: `http://127.0.0.1:8000/docs` · Health check: `http://127.0.0.1:8000/api/health`

**Terminal 3 — Frontend Dev Server:**
```bash
cd frontend
npm run dev
```
Open `http://127.0.0.1:5173/` (Vite proxies `/api/*` → `http://127.0.0.1:8000`).

---

## Docker Deployment (Recommended)

Run the entire stack (**Ollama + FastAPI Backend + Nginx/React Frontend**) with persistent volumes and automatic ChromaDB corpus ingestion:

```bash
docker compose up --build -d
```

- **App UI:** `http://localhost:8080`
- **Backend API & Docs:** `http://localhost:8000/docs`
- **Ollama:** `http://localhost:11434` *(auto-pulls `llama3.2` on first launch via `ollama-init`)*

Useful commands:
```bash
docker compose logs -f            # follow logs
docker compose ps                 # check container health
docker compose down               # stop stack (volumes persist data & models)
```

> **Optional GPU:** Uncomment the `deploy.resources.reservations.devices` block under `ollama` in `docker-compose.yml` if deploying on a Linux host with an NVIDIA GPU and the NVIDIA Container Toolkit.

### Deploy 24/7 for FREE on Render (No Card Required — Hybrid Cloud Mode)

The repo stays **100% offline/local by default** (`LLM_PROVIDER=ollama`, `RETRIEVER_BACKEND=chroma`). For a **permanent 24/7 zero-card URL**, `render.yaml` switches cleanly to a slim cloud container (`backend/Dockerfile.cloud` + `requirements-cloud.txt`, `< 150 MB RAM`):

- **Frontend:** Render Static Site (`plan: free`, no card)
- **Backend:** Render Free Docker Web Service (`LLM_PROVIDER=gemini` or `groq`, `RETRIEVER_BACKEND=tfidf` pure-Python cosine retrieval, **no persistent disk, no card required**)

Steps:
1. Get a free **Gemini API key** at [Google AI Studio](https://aistudio.google.com/apikey) *(or a free Groq key at [console.groq.com](https://console.groq.com/) if you change `LLM_PROVIDER=groq`)*.
2. Open [Render Dashboard](https://dashboard.render.com/) → **New +** → **Blueprint**.
3. Connect `Anshpal-2312139/AI-Powered-Multilingual-Legal-Aid-Assistant`, branch `feat/editorial-ui-and-multilingual-chat`.
4. Enter the prompted environment variables:
   - `nyaya-setu-frontend` → `VITE_API_BASE_URL` = `https://<your-backend>.onrender.com/api`
   - `nyaya-setu-backend` → `CORS_ORIGINS` = `https://<your-frontend>.onrender.com`
   - `nyaya-setu-backend` → `GEMINI_API_KEY` = your free key *(leave `GROQ_API_KEY` blank unless using Groq)*
5. Click **Apply** — both services build and stay online 24/7 (`git push` auto-redeploys).

> **Note:** Render Free sleeps after 15 minutes of inactivity (~30–50s wake-up on the first visit), and in cloud mode prompts are sent to the configured API instead of local Ollama. Local **Docker Compose** always remains 100% private and offline.

---

## Deployment Checklist (Manual / Split Hosting)

1. **Environment variables:** Configure `.env` (from `.env.example`):
   - `OLLAMA_BASE_URL` — URL of your running Ollama instance
   - `LLM_MODEL` — defaults to `llama3.2`
   - `CORS_ORIGINS` — comma-separated list of allowed frontend origins (e.g. `https://nyaya-setu.example.com`)
   - `RETRIEVAL_RELEVANCE_THRESHOLD` (`0.32`), `RETRIEVAL_MAX_CORRECTION_ATTEMPTS` (`1`)
   - On split frontend/backend hosts, set `VITE_API_BASE_URL=https://api.example.com/api` before building the frontend.
2. **Vector database:** Run `python scripts/ingest_corpus.py --reset` once in the backend environment before serving traffic (or mount a persistent volume at `backend/data/chroma/`).
3. **Production frontend build:**
   ```bash
   cd frontend
   npm run build
   npm run preview   # or serve frontend/dist/ via Nginx / Caddy / static host
   ```
4. **Production backend command:**
   ```bash
   cd backend
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
5. **Pre-deploy verification:**
   ```bash
   pytest backend/tests
   npm --prefix frontend run build
   ```

---

## Latest Measured Legal RAG Benchmark

Dataset: `backend/data/benchmarks/legal_rag_benchmark.json` (8 in-scope queries + 2 out-of-scope negative controls, `backend=chroma`, `top_k=3`, `threshold=0.32`):

| Metric | Baseline | Iterative Retrieval Correction |
|---|---:|---:|
| **Hit@3** | 100.0% | **100.0%** |
| **Precision@3** | 41.7% | **66.7%** |
| **MRR** | 1.00 | **1.00** |
| **Out-of-Scope Rejection Rate** | 0.0% | **100.0%** |
| **Avg Returned Passages** | 3.0 | **1.7** |

Re-run anytime from `/benchmark` or via `POST /api/benchmark/run`.

---

## Legal Corpus Ingestion

To add real Indian statutes (Constitution, IPC, BNS, CrPC, RTI Act, Consumer Protection Act), place the source files referenced in `backend/data/legal_sources/registry.yaml`, mark them ready, and re-run:
```bash
cd backend
python scripts/ingest_corpus.py --reset
```

---

## Known Limitations

- **Default corpus is synthetic:** Real statutory files in `registry.yaml` are marked `requires_download`, so out-of-the-box ChromaDB contains 13 synthetic development chunks.
- **TTS & OCR notes:** `gTTS` requires internet access (unlike Ollama/ChromaDB/NLLB-200); `easyocr` is optional and not included in `requirements.txt` by default to keep installs lighter.
- **Small local LLM trade-offs:** `llama3.2` (3B) is fast on 4 GB GPUs, though switching mid-conversation languages in `Auto` mode can retain prior-turn language momentum unless a specific language is selected in the dropdown.
- **Disclaimer:** Nyaya Setu provides general legal information for educational and assistance purposes only and is not a substitute for qualified legal counsel.

---

## Credits

Local editorial photographs in `frontend/public/images/` were sourced from Wikimedia Commons (Supreme Court of India dome, classical Justitia statue, library ceiling fresco, and legal gavel photographs) for offline-ready display.

*Developed as a B.Tech Major Project.*
