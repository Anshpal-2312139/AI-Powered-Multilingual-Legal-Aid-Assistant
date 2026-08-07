import re
import logging
from typing import Dict, Any, List
from app.api.schemas.assistant import AssistantRequest, AssistantResponse, SourceChunk
from app.services.llm_service import _call_ollama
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
            answer = _call_ollama(prompt, system=system_prompt, require_json=False)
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
            answer = _call_ollama(prompt, system=system_prompt, require_json=False)
        except Exception as e:
            logger.error(f"LLM Error in guide mode: {e}")
            answer = "I'm sorry, I encountered an error while generating the guide."
            
        return AssistantResponse(answer=answer, sources=sources, mode="guide")

assistant_service = AssistantService()
