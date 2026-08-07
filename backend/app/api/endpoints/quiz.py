from fastapi import APIRouter, HTTPException, status
from app.api.schemas.quiz import (
    QuizGenerationRequest, 
    QuizSafeModel, 
    QuizSubmissionRequest,
    QuizEvaluationResponse
)
from app.services.quiz_service import quiz_service

router = APIRouter()

@router.post("/generate", response_model=QuizSafeModel, summary="Generate document understanding check")
async def generate_quiz(request: QuizGenerationRequest):
    """
    Generates 5 multiple-choice questions for the document and returns them (without answers).
    """
    try:
        return quiz_service.generate_quiz(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post("/evaluate", response_model=QuizEvaluationResponse, summary="Evaluate document understanding check")
async def evaluate_quiz(request: QuizSubmissionRequest):
    """
    Evaluates submitted answers and returns score + explanations for missed questions.
    """
    try:
        return quiz_service.evaluate_quiz(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
