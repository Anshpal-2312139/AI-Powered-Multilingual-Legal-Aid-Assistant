from fastapi import APIRouter, HTTPException, Depends
from app.api.schemas.assistant import AssistantRequest, AssistantResponse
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
