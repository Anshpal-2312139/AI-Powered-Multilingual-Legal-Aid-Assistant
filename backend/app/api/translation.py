from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel
from app.services.translation_service import translator_service

router = APIRouter(prefix="/api/translation", tags=["Translation"])

class TranslationRequest(BaseModel):
    analysis: dict
    target_language: str

@router.post("/translate")
async def translate_analysis_endpoint(request: TranslationRequest):
    """
    Translates the relevant explanation text in an analysis response.
    Returns a new dict with translated narrative fields and original structured fields.
    """
    try:
        translated_data = translator_service.translate_analysis(
            analysis_data=request.analysis,
            target_lang=request.target_language
        )
        return translated_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
