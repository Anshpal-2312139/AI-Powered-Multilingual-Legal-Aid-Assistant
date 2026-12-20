from fastapi import APIRouter, HTTPException, Depends
from app.api.schemas.assistant import (
    AssistantRequest,
    AssistantResponse,
    GeneralQuestionRequest,
    GeneralQuestionResponse,
)
from app.services.assistant_service import assistant_service

router = APIRouter(prefix="/assistant", tags=["Assistant"])

@router.post("/chat", response_model=AssistantResponse)
def chat_with_assistant(request: AssistantRequest):
    """
    Process an assistant query based on the specified mode (ask, guide, show).
    """
    try:
        response = assistant_service.process_query(request)
        return response
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ask-general", response_model=GeneralQuestionResponse)
def ask_general_question(request: GeneralQuestionRequest):
    """
    Answer a standalone legal problem or question typed in any language,
    without requiring an uploaded document.
    """
    try:
        return assistant_service.answer_general_question(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
