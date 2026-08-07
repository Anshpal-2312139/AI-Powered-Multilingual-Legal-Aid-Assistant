import logging
from typing import Dict, Any, List
from app.api.schemas.quiz import (
    QuizStoreModel, 
    QuizSafeModel, 
    QuizGenerationRequest, 
    QuizSubmissionRequest,
    QuizEvaluationResponse,
    QuestionResult
)
from app.services.llm_service import generate_structured
from app.repositories import extraction_store

logger = logging.getLogger(__name__)

class QuizService:
    def __init__(self):
        # In-memory store: Dict[document_id, QuizStoreModel]
        self._quiz_store: Dict[str, QuizStoreModel] = {}

    def generate_quiz(self, request: QuizGenerationRequest) -> QuizSafeModel:
        logger.info(f"Generating quiz for {request.document_id} in {request.language}")
        
        # 1. Load document context
        extraction = extraction_store.load(request.document_id)
        if not extraction or not extraction.pages:
            raise ValueError(f"No document context found for ID {request.document_id}")
            
        # Compile text from pages
        # For very long documents, we might just take the first and last few pages, 
        # or just concatenate up to a certain limit.
        text_parts = []
        for page in extraction.pages:
            if page.has_text:
                text_parts.append(f"--- Page {page.page_number} ---\n{page.text}")
        
        # Limit context to avoid context window explosion
        context_text = "\n\n".join(text_parts)[:15000] 

        system_prompt = (
            f"You are a strict, highly accurate document analysis AI. "
            f"Your task is to evaluate the user's comprehension of the provided document by creating exactly 5 multiple choice questions. "
            f"Generate all questions and text in this language: {request.language}. "
            f"Output ONLY valid JSON matching the requested schema."
        )
        
        prompt = (
            f"DOCUMENT CONTEXT:\n{context_text}\n\n"
            f"Please generate exactly 5 document-specific multiple-choice questions (MCQs) based ONLY on the verified critical facts above. "
            f"Prioritize: deadlines, required actions, document purpose, obligations, important dates, and amounts. "
            f"Avoid trivia and trick questions. Each question MUST have exactly 4 options and exactly 1 correct answer. "
            f"Ensure the evidence snippet is a short verbatim quote from the document proving the correct answer, and include the correct page number."
        )

        try:
            quiz = generate_structured(prompt, QuizStoreModel, system_prompt=system_prompt)
        except Exception as e:
            logger.error(f"Failed to generate quiz: {e}")
            raise RuntimeError("Failed to generate document understanding check. Please try again.")

        # Store the full quiz (with answers) server-side
        self._quiz_store[request.document_id] = quiz
        
        # Return safe model (without answers)
        safe_questions = [
            q.model_dump(include={"id", "question", "options"}) for q in quiz.questions
        ]
        return QuizSafeModel(questions=safe_questions)

    def evaluate_quiz(self, request: QuizSubmissionRequest) -> QuizEvaluationResponse:
        logger.info(f"Evaluating quiz for {request.document_id}")
        
        quiz = self._quiz_store.get(request.document_id)
        if not quiz:
            raise ValueError("No active quiz found for this document. Please generate a new one.")
            
        results = []
        score = 0
        
        for q_key in quiz.questions:
            selected_option_id = request.answers.get(q_key.id)
            is_correct = (selected_option_id == q_key.correct_option_id)
            
            if is_correct:
                score += 1
                
            results.append(QuestionResult(
                question_id=q_key.id,
                is_correct=is_correct,
                selected_option_id=selected_option_id,
                correct_option_id=q_key.correct_option_id,
                explanation=q_key.explanation,
                evidence_page_num=q_key.evidence_page_num,
                evidence_snippet=q_key.evidence_snippet
            ))
            
        return QuizEvaluationResponse(
            score=score,
            total=len(quiz.questions),
            results=results
        )

quiz_service = QuizService()
