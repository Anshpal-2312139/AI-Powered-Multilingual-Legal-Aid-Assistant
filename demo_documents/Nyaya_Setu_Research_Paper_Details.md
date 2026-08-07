# Nyaya Setu: Bridge to Justice
## AI-Powered Multilingual Legal Aid Assistant

---

### 1. Project Overview: What it Does
**Nyaya Setu** (formerly LegalAid AI) is an offline, privacy-first, AI-driven legal document understanding platform. It is designed to bridge the gap between complex legal terminology and the common citizen. 
Users can upload complex Indian legal documents—such as FIRs, Rental Agreements, Court Notices, and RTI Acts—and the system automatically analyzes, extracts, summarizes, and explains the contents in plain English and regional Indian languages. 

---

### 2. Core Features Provided
1. **Universal Document Processing**: Supports standard PDFs as well as scanned documents/images via Optical Character Recognition (OCR).
2. **Automated Information Extraction**: Automatically identifies and extracts critical entities such as the **Parties Involved**, **Important Dates/Deadlines**, **Financial Amounts**, and **Key Obligations**.
3. **Multilingual Translation**: Translates complex legal extraction and summaries into regional Indian languages (e.g., Hindi, Tamil, Bengali) to remove the language barrier.
4. **Interactive AI Assistant (RAG)**: A chat interface where users can ask questions about their specific document. The AI grounds its answers strictly in the uploaded text.
5. **"Show Me Where" (Evidence Grounding)**: Whenever the AI makes a claim or extracts a fact, it provides a citation linking directly back to the exact paragraph in the source document.
6. **Check Understanding (MCQ Generation)**: Generates a short, dynamic multiple-choice quiz based on the document to ensure the user actually understands the terms they are agreeing to.
7. **Questions for Your Lawyer**: Automatically suggests 3-5 critical questions the user should ask legal counsel before signing or acting on the document.
8. **Voice Synthesis (TTS)**: Can read the simplified legal summaries aloud for accessibility.

---

### 3. How the Features Work (Technical Workflow)
- **Ingestion & OCR**: When a user uploads a PDF, the backend (`PyMuPDF`) attempts to extract text. If the text density is too low (indicating a scanned document), the system automatically triggers an OCR fallback using `easyocr` to read the text from the images.
- **Chunking & Vectorization**: The extracted text is divided into manageable paragraphs. Each paragraph is passed through an embedding model (`sentence-transformers`), which converts the text into mathematical vectors. These are stored in a local vector database (`ChromaDB`).
- **Semantic Search (RAG)**: When a user asks a question, the system converts the question into a vector and queries `ChromaDB` for the most semantically similar paragraphs.
- **LLM Reasoning**: The retrieved paragraphs are injected into a strict prompt and sent to a local Large Language Model (`Llama 3`). The LLM reads the context and generates an accurate, hallucination-free answer.
- **Translation Pipeline**: To translate content, the backend intercepts the LLM output and passes it through an offline neural machine translation model (`NLLB-200`) before sending it back to the frontend.

---

### 4. Benefits for the User
- **Privacy & Security**: Because all AI models run 100% locally on the user's machine, highly sensitive documents (like NDAs, police reports, or financial contracts) are never sent to external servers (like OpenAI or Google).
- **Cost Reduction**: It democratizes legal understanding, allowing users to comprehend the baseline facts of their case without having to immediately pay expensive consultation fees just to get a summary.
- **Accessibility**: The combination of multilingual support, plain-language simplification, and Voice TTS ensures that citizens with lower literacy or no English proficiency can still understand their legal rights.
- **Risk Mitigation**: Features like the "Understanding Quiz" and "Lawyer Questions" actively prevent users from blindly signing predatory contracts.

---

### 5. Technology Stack & Rationale
The project is built using a modern, decoupled architecture:
- **Frontend**: **React** paired with **Vite**. *Rationale*: Provides a lightning-fast, reactive user interface with state management suited for dynamic chats and dashboards.
- **Backend**: **FastAPI** (Python). *Rationale*: Python is the native ecosystem for AI/ML. FastAPI provides asynchronous request handling, which is crucial for long-running AI inference tasks.
- **Language Model (LLM)**: **Llama 3 (via Ollama)**. *Rationale*: Llama 3 offers state-of-the-art reasoning capabilities in a small parameter size, making it feasible to run locally on consumer hardware without compromising on logical accuracy.
- **Vector Database**: **ChromaDB**. *Rationale*: A lightweight, open-source embedding database that runs locally without requiring a separate Docker container or cloud instance.
- **Embeddings Model**: **all-MiniLM-L6-v2**. *Rationale*: Highly optimized for fast, accurate semantic mapping on CPUs.
- **Translation**: **Meta's NLLB-200** (No Language Left Behind). *Rationale*: Specifically designed for low-resource languages, providing excellent coverage for regional Indian dialects offline.
- **OCR Engine**: **EasyOCR**. *Rationale*: A robust, PyTorch-based optical character recognition library that handles complex document layouts better than legacy tools like Tesseract.

---

### 6. Datasets and Knowledge Base
- **Pre-trained Knowledge**: The system relies on the massive pre-training datasets of Llama 3 (for general reasoning and structural understanding of legal concepts) and NLLB-200 (for cross-lingual grammar mapping).
- **RAG Corpus Data**: The architecture supports ingesting custom Markdown/Text files containing Indian Penal Code (IPC), Bharatiya Nyaya Sanhita (BNS), or RTI regulations into `ChromaDB`. This allows the AI to cross-reference the user's uploaded document with actual standing Indian law.
- **Synthetic Testing Data**: During development, synthetic anonymized datasets (e.g., standard NDAs, Rental Agreements, and Employment Contracts) were used to rigorously evaluate the extraction precision and RAG recall metrics.

---
*Generated for the Nyaya Setu Major Project Research Paper.*
