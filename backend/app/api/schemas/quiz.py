from typing import List, Dict, Optional
from pydantic import BaseModel, Field

class QuizOption(BaseModel):
    id: str = Field(..., description="A unique identifier for this option (e.g., 'a', 'b', 'c', 'd')")
    text: str = Field(..., description="The text of the option")

class QuizQuestion(BaseModel):
    id: str = Field(..., description="A unique identifier for the question")
    question: str = Field(..., description="The multiple choice question")
    options: List[QuizOption] = Field(..., description="The list of 4 possible options")

class QuizQuestionKey(QuizQuestion):
    correct_option_id: str = Field(..., description="The ID of the correct option")
    explanation: str = Field(..., description="A simple explanation of the correct concept")
    evidence_page_num: int = Field(..., description="The page number where the evidence is found")
    evidence_snippet: str = Field(..., description="A short verbatim snippet from the document proving the answer")

class QuizStoreModel(BaseModel):
    questions: List[QuizQuestionKey] = Field(..., min_length=5, max_length=5)

class QuizSafeModel(BaseModel):
    questions: List[QuizQuestion]

class QuizGenerationRequest(BaseModel):
    document_id: str
    language: str = "English"

class QuizSubmissionRequest(BaseModel):
    document_id: str
    answers: Dict[str, str] = Field(..., description="Dictionary mapping question_id to selected option_id")

class QuestionResult(BaseModel):
    question_id: str
    is_correct: bool
    selected_option_id: Optional[str] = None
    correct_option_id: str
    explanation: str
    evidence_page_num: int
    evidence_snippet: str

class QuizEvaluationResponse(BaseModel):
    score: int
    total: int = 5
    results: List[QuestionResult]
