import re
import logging
from typing import Dict, Any, List
from app.api.schemas.assistant import (
    AssistantRequest,
    AssistantResponse,
    SourceChunk,
    GeneralQuestionRequest,
    GeneralQuestionResponse,
    LegalSourceReference,
)
from app.config import LLM_PROVIDER
from app.services.llm_service import LLMServiceError, _call_ollama, call_llm, call_llm_chat
from app.services.retrieval.factory import get_retriever
from app.services.retrieval.corrective import retrieve_with_correction
from app.repositories import extraction_store

logger = logging.getLogger(__name__)

def _simple_search(query: str, extraction, top_k: int = 3) -> List[Dict]:
    """Simple keyword matching over pages. In production, use embeddings."""
    if not extraction or not extraction.pages:
        return []
    
    # Very basic search based on query keywords
    cleaned_query = re.sub(r'[^\w\s]', '', query.lower())
    keywords = set(cleaned_query.split())
    keywords = {k for k in keywords if len(k) > 3} # ignore small words
    
    scored_pages = []
    for page in extraction.pages:
        if not page.has_text:
            continue
        text_lower = page.text.lower()
        score = sum(1 for k in keywords if k in text_lower)
        
        # If no keywords match, fall back to returning first pages
        if not keywords:
            score = 1
            
        scored_pages.append({
            "page_num": page.page_number,
            "text": page.text,
            "score": score
        })
        
    scored_pages.sort(key=lambda x: x["score"], reverse=True)
    
    # If scores are 0, return top pages
    if scored_pages and scored_pages[0]["score"] == 0 and keywords:
        return scored_pages[:top_k]
        
    # Return top_k matching
    return [p for p in scored_pages if p["score"] > 0][:top_k] or scored_pages[:top_k]

def _detect_query_language_rule(query: str) -> str:
    """Build a crisp language directive so small local LLMs reply in the user's language."""
    script_checks = [
        (r"[\u0900-\u097F]", "the exact same language as the user using Devanagari script (Hindi or Marathi — match the user's language)"),
        (r"[\u0B80-\u0BFF]", "Tamil using Tamil script"),
        (r"[\u0C00-\u0C7F]", "Telugu using Telugu script"),
        (r"[\u0980-\u09FF]", "Bengali using Bengali script"),
        (r"[\u0A80-\u0AFF]", "Gujarati using Gujarati script"),
        (r"[\u0A00-\u0A7F]", "Punjabi using Gurmukhi script"),
        (r"[\u0C80-\u0CFF]", "Kannada using Kannada script"),
        (r"[\u0D00-\u0D7F]", "Malayalam using Malayalam script"),
        (r"[\u0600-\u06FF]", "Urdu/Arabic using the same script as the user"),
    ]
    for pattern, target in script_checks:
        if re.search(pattern, query):
            return f"You MUST respond entirely in {target}."

    # Check if query contains non-ASCII letters (other languages like French, Spanish, CJK, etc.)
    if any(ord(ch) > 127 and ch.isalpha() for ch in query):
        return "You MUST respond entirely in the exact same language and script as the user's question."

    # Latin script: distinguish simple Hinglish markers from English without priming Hindi for English queries.
    hinglish_markers = {
        "kya", "kaise", "kahan", "kab", "kyun", "kyunki", "mera", "meri", "mere",
        "nahi", "nhi", "hai", "hain", "ho", "gaya", "gayi", "karein", "karna",
        "karu", "karoon", "chahiye", "paisa", "paise", "ghar", "makaan", "malik",
        "batao", "bataiye", "mujhe", "hum", "aap", "uska", "unki", "wala", "wali",
    }
    words = set(re.findall(r"[a-z]+", query.lower()))
    if len(words & hinglish_markers) >= 2:
        return "The user wrote in Hinglish (Hindi in Roman script). Respond clearly in simple Hinglish using Roman script."

    return "Respond strictly in clear, simple English. Do NOT switch to another language."


class AssistantService:
    def process_query(self, request: AssistantRequest) -> AssistantResponse:
        logger.info(f"Processing assistant request for {request.document_id} in mode {request.mode}")
        
        # 1. Retrieve document context
        extraction = extraction_store.load(request.document_id)
        if not extraction:
            raise ValueError(f"No document context found for ID {request.document_id}")
            
        if request.mode == "show":
            return self._handle_show_mode(request, extraction)
        elif request.mode == "ask":
            return self._handle_ask_mode(request, extraction)
        elif request.mode == "guide":
            return self._handle_guide_mode(request, extraction)
        else:
            raise ValueError(f"Unknown mode: {request.mode}")

    def _handle_show_mode(self, request: AssistantRequest, extraction) -> AssistantResponse:
        if not request.query:
            return AssistantResponse(answer="Please provide a query to search for.", mode="show")
            
        chunks = _simple_search(request.query, extraction, top_k=2)
        if not chunks:
            return AssistantResponse(answer="Could not find any relevant sections for that query.", mode="show")
            
        sources = [SourceChunk(page_num=c["page_num"], text=c["text"]) for c in chunks]
        
        answer = "Here are the most relevant sections I found:\n\n"
        for i, chunk in enumerate(chunks, 1):
            answer += f"**Result {i} (Page {chunk['page_num']}):**\n> {chunk['text'].replace(chr(10), ' ')}\n\n"
            
        return AssistantResponse(answer=answer.strip(), sources=sources, mode="show")

    def _handle_ask_mode(self, request: AssistantRequest, extraction) -> AssistantResponse:
        if not request.query:
            return AssistantResponse(answer="Please provide a question.", mode="ask")
            
        chunks = _simple_search(request.query, extraction, top_k=5)
        sources = [SourceChunk(page_num=c["page_num"], text=c["text"]) for c in chunks]
        
        context_text = "\n\n".join([f"--- Page {c['page_num']} ---\n{c['text']}" for c in chunks])
        
        system_prompt = (
            "You are a helpful legal AI assistant. "
            "Answer the user's question ONLY using the provided document context. "
            "If the answer is not in the context, say 'I cannot find the answer in this document.' "
            "Be concise and professional. Do not provide external legal advice."
        )
        if request.language and request.language.lower() != "english":
            system_prompt += f" You MUST answer the user's question in the {request.language} language using its native script/alphabet (e.g., Devanagari if Hindi)."
        
        prompt = f"DOCUMENT CONTEXT:\n{context_text}\n\nUSER QUESTION: {request.query}\n\nANSWER:"
        
        try:
            answer = (
                _call_ollama(prompt, system=system_prompt, require_json=False)
                if LLM_PROVIDER.lower() == "ollama"
                else call_llm(prompt, system=system_prompt, require_json=False)
            )
        except Exception as e:
            logger.error(f"LLM Error in ask mode: {e}")
            answer = "I'm sorry, I encountered an error while thinking. Please try again."
            
        return AssistantResponse(answer=answer, sources=sources, mode="ask")

    def _handle_guide_mode(self, request: AssistantRequest, extraction) -> AssistantResponse:
        chunks = _simple_search("summary obligations dates requirements", extraction, top_k=8)
        sources = [SourceChunk(page_num=c["page_num"], text=c["text"]) for c in chunks]
        
        context_text = "\n\n".join([f"--- Page {c['page_num']} ---\n{c['text']}" for c in chunks])
        
        system_prompt = "You are a helpful legal AI assistant. Your task is to provide a structured guide to this document."
        if request.language and request.language.lower() != "english":
            system_prompt += f" You MUST generate the guide entirely in the {request.language} language using its native script/alphabet (e.g., Devanagari if Hindi)."
        
        prompt = (
            f"DOCUMENT CONTEXT:\n{context_text}\n\n"
            "Based on the above context, generate a structured markdown guide containing:\n"
            "- What the document is about\n"
            "- Important dates/deadlines\n"
            "- Explicit obligations\n"
            "- Required actions\n"
            "- Important attention points\n"
            "- Unclear items that may need professional verification\n\n"
            "Format your response in Markdown with appropriate headings. "
            "Do not turn this into autonomous legal strategy."
        )
        
        try:
            answer = (
                _call_ollama(prompt, system=system_prompt, require_json=False)
                if LLM_PROVIDER.lower() == "ollama"
                else call_llm(prompt, system=system_prompt, require_json=False)
            )
        except Exception as e:
            logger.error(f"LLM Error in guide mode: {e}")
            answer = "I'm sorry, I encountered an error while generating the guide."
            
        return AssistantResponse(answer=answer, sources=sources, mode="guide")

    def answer_general_question(self, request: GeneralQuestionRequest) -> GeneralQuestionResponse:
        """Answer a standalone legal problem/question in any language without requiring a document."""
        query = request.query.strip()
        if not query:
            raise ValueError("Please describe your problem or question.")

        logger.info("Processing general legal question (language=%s)", request.language)

        # Retrieve and verify relevant legal corpus chunks via Iterative Retrieval Correction.
        relevant_chunks = []
        sources: List[LegalSourceReference] = []
        try:
            report = retrieve_with_correction(query, retriever=get_retriever(), top_k=3)
            if report.sufficient_evidence:
                for r in report.results:
                    relevant_chunks.append(r)
                    sources.append(
                        LegalSourceReference(
                            chunk_id=r.chunk_id,
                            source_id=r.source_id,
                            section=r.section,
                            score=round(r.score, 3),
                        )
                    )
        except Exception as e:
            logger.warning("Legal corpus corrective retrieval failed for general query: %s", e)

        requested_lang = (request.language or "Auto").strip()
        if requested_lang.lower() == "auto":
            language_rule = _detect_query_language_rule(query)
        else:
            language_rule = (
                f"You MUST respond entirely in {requested_lang} using its native script."
            )

        system_prompt = (
            "You are Nyaya Setu, a helpful, empathetic Indian legal-aid AI assistant engaged in a continuous chat. "
            "Use the conversation history to answer follow-up questions directly and concisely without repeating "
            "previous answers unnecessarily. Organize helpful replies with brief headings or bullet points when useful. "
            "Do not fabricate specific section numbers or court orders; if unsure about an exact law, "
            "say so clearly. Remember this is general legal information, not a substitute for a qualified lawyer. "
            f"{language_rule}"
        )

        # Keep recent turns bounded so local Ollama stays fast within its context window.
        recent_history = request.history[-12:]
        chat_messages: List[Dict[str, str]] = [
            {"role": msg.role, "content": msg.content.strip()}
            for msg in recent_history
            if msg.content.strip()
        ]

        user_content = query
        if relevant_chunks:
            formatted = [
                f"- [{c.source_id} | {c.section}]: {c.text}"
                for c in relevant_chunks
            ]
            user_content = (
                "RELEVANT LEGAL REFERENCE EXCERPTS (use only if directly applicable):\n"
                + "\n".join(formatted)
                + f"\n\nUSER MESSAGE:\n{query}"
            )
        chat_messages.append({"role": "user", "content": user_content})

        try:
            answer = call_llm_chat(chat_messages, system=system_prompt)
        except LLMServiceError as e:
            logger.error("LLM Error in general chat mode: %s", e)
            raise RuntimeError(f"AI service unavailable: {e}") from e
        except Exception as e:
            logger.error("LLM Error in general chat mode: %s", e)
            raise RuntimeError("I'm sorry, I couldn't reach the AI model right now. Please check your configuration and try again.") from e

        return GeneralQuestionResponse(
            answer=answer.strip(),
            language=requested_lang,
            sources=sources,
        )

assistant_service = AssistantService()
