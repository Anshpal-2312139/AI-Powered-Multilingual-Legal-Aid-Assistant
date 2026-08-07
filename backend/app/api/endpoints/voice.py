from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from app.services.voice_service import voice_service
from app.api.schemas.voice import VoiceTranscriptionResponse, VoiceSynthesisRequest

router = APIRouter(prefix="/voice", tags=["Voice"])

@router.post("/transcribe", response_model=VoiceTranscriptionResponse)
async def transcribe(audio: UploadFile = File(...)):
    """
    Accepts an audio file upload and returns the transcribed text.
    """
    try:
        audio_bytes = await audio.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty audio file")
            
        transcript, language = await voice_service.transcribe_audio(audio_bytes)
        return VoiceTranscriptionResponse(text=transcript, language=language)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")

@router.post("/synthesize")
async def synthesize(request: VoiceSynthesisRequest):
    """
    Accepts text and language, and returns the synthesized audio (MP3).
    """
    try:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="Empty text provided")
            
        audio_data = await voice_service.synthesize_speech(request.text, request.language)
        return Response(content=audio_data, media_type="audio/mpeg")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(e)}")
