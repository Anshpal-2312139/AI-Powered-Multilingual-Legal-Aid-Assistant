import logging
import json
from app.api.schemas.lawyer_questions import LawyerQuestionsRequest, LawyerQuestionsResponse, LawyerQuestionGroup
from app.services.llm_service import _call_ollama
from app.repositories import extraction_store
from app.services.translation_service import translator_service

logger = logging.getLogger(__name__)

class LawyerService:
    def generate_questions(self, request: LawyerQuestionsRequest) -> LawyerQuestionsResponse:
        logger.info(f"Generating lawyer questions for {request.document_id} in {request.language}")
        
        extraction = extraction_store.load(request.document_id)
        if not extraction:
            raise ValueError(f"No document context found for ID {request.document_id}")
            
        # Compile document text
        doc_text = ""
        for page in extraction.pages[:10]: # Limit to first 10 pages for context window
            doc_text += f"\n--- Page {page.page_number} ---\n{page.text}\n"

        system_prompt = (
            "You are a legal AI assistant. Your task is to analyze a document and generate "
            "a structured list of important questions the user should ask a qualified lawyer.\n"
            "Rules:\n"
            "1. Group questions by topic (e.g., 'Deadlines', 'Obligations', 'Unclear Clauses', 'Required Actions').\n"
            "2. For each question, provide a brief 'reason' explaining why it matters.\n"
            "3. Do NOT invent issues that are not present in the document.\n"
            "4. Do NOT provide legal advice.\n"
            "5. Return the result strictly as a JSON object matching the requested schema in English."
        )

        prompt = (
            f"DOCUMENT CONTEXT:\n{doc_text}\n\n"
            "Generate the JSON response with the following structure:\n"
            "{\n"
            '  "groups": [\n'
            "    {\n"
            '      "topic": "Topic Name",\n'
            '      "questions": [\n'
            "        {\n"
            '          "question_text": "The question to ask the lawyer",\n'
            '          "reason": "Why this matters"\n'
            "        }\n"
            "      ]\n"
            "    }\n"
            "  ]\n"
            "}"
        )

        try:
            response_json = _call_ollama(prompt, system=system_prompt, require_json=True)
            data = json.loads(response_json)
            
            # Translate if requested
            if request.language and request.language.lower() != "english":
                data = translator_service.translate_lawyer_questions(data, request.language)
                
            return LawyerQuestionsResponse(**data)
        except Exception as e:
            logger.error(f"Error generating lawyer questions: {e}")
            raise Exception("Failed to generate questions. Please try again.")

lawyer_service = LawyerService()
