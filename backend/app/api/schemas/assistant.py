from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class AssistantRequest(BaseModel):
    document_id: str = Field(..., description="ID of the document to chat about")
    mode: str = Field(..., description="Mode of the assistant: 'ask', 'guide', 'show'")
    query: Optional[str] = Field(None, description="The user's query for 'ask' or 'show' modes")

class SourceChunk(BaseModel):
    page_num: int
    text: str
    
class AssistantResponse(BaseModel):
    answer: str = Field(..., description="The assistant's response in markdown")
    sources: List[SourceChunk] = Field(default_factory=list, description="Source context used for the response")
    mode: str = Field(..., description="The mode that was executed")
