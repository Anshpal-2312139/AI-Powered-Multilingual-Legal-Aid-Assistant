from pydantic import BaseModel, Field

class VoiceSynthesisRequest(BaseModel):
    text: str = Field(description="The text to synthesize into speech.")
    language: str = Field(description="The language of the text (e.g., 'English', 'Hindi').")

class VoiceTranscriptionResponse(BaseModel):
    text: str = Field(description="The transcribed text.")
    language: str = Field(description="The detected language.")
