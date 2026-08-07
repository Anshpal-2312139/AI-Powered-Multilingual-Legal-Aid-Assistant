from fastapi import APIRouter, HTTPException, status
from app.api.schemas.lawyer_questions import LawyerQuestionsRequest, LawyerQuestionsResponse
from app.services.lawyer_service import lawyer_service

router = APIRouter()

@router.post("/generate", response_model=LawyerQuestionsResponse, summary="Generate questions for a lawyer")
async def generate_lawyer_questions(request: LawyerQuestionsRequest):
    """
    Generates document-specific questions grouped by topic to ask a lawyer.
    """
    try:
        return lawyer_service.generate_questions(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
