from pydantic import BaseModel, Field
from typing import List, Optional

class LawyerQuestionsRequest(BaseModel):
    document_id: str = Field(..., description="ID of the document to generate questions for")
    language: str = Field("English", description="Target language for the generated questions")

class LawyerQuestion(BaseModel):
    question_text: str = Field(..., description="The actual question to ask the lawyer")
    reason: str = Field(..., description="Brief explanation of why this question is important to ask")

class LawyerQuestionGroup(BaseModel):
    topic: str = Field(..., description="The category/topic of these questions (e.g., 'Deadlines', 'Obligations')")
    questions: List[LawyerQuestion] = Field(..., description="List of questions under this topic")

class LawyerQuestionsResponse(BaseModel):
    groups: List[LawyerQuestionGroup] = Field(..., description="Grouped questions for the lawyer")
