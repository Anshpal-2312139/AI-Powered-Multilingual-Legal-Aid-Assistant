from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal

class AssistantRequest(BaseModel):
    document_id: str = Field(..., description="ID of the document to chat about")
    mode: str = Field(..., description="Mode of the assistant: 'ask', 'guide', 'show'")
    query: Optional[str] = Field(None, description="The user's query for 'ask' or 'show' modes")
    language: str = Field("English", description="The language for the response")

class SourceChunk(BaseModel):
    page_num: int
    text: str
    
class AssistantResponse(BaseModel):
    answer: str = Field(..., description="The assistant's response in markdown")
    sources: List[SourceChunk] = Field(default_factory=list, description="Source context used for the response")
    mode: str = Field(..., description="The mode that was executed")

class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=6000)

class GeneralQuestionRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="User's legal problem or follow-up question in any language")
    language: str = Field("Auto", description="Preferred response language, or 'Auto' to reply in the user's language")
    history: List[ChatMessage] = Field(default_factory=list, description="Previous conversation turns for continuous chat")

class LegalSourceReference(BaseModel):
    chunk_id: str
    source_id: str
    section: str = ""
    score: float = 0.0

class GeneralQuestionResponse(BaseModel):
    answer: str = Field(..., description="The AI assistant's answer in markdown/plain text")
    language: str = Field(..., description="The requested language setting")
    sources: List[LegalSourceReference] = Field(default_factory=list, description="Relevant legal corpus chunks retrieved, if any")
