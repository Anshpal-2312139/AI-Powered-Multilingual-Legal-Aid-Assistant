import pytest
from unittest.mock import patch, MagicMock
from app.api.schemas.quiz import (
    QuizStoreModel, QuizQuestionKey, QuizOption, 
    QuizGenerationRequest, QuizSubmissionRequest
)
from app.services.quiz_service import QuizService

@pytest.fixture
def quiz_service():
    return QuizService()

@pytest.fixture
def mock_extraction():
    with patch("app.services.quiz_service.extraction_store") as mock:
        yield mock

@pytest.fixture
def mock_generate():
    with patch("app.services.quiz_service.generate_structured") as mock:
        yield mock

def test_generate_quiz(quiz_service, mock_extraction, mock_generate):
    # Setup
    extraction_instance = MagicMock()
    mock_extraction.load.return_value = extraction_instance
    page_mock = MagicMock(page_number=1, text="Test page content", has_text=True)
    extraction_instance.pages = [page_mock]
    
    mock_quiz = QuizStoreModel(questions=[
        QuizQuestionKey(
            id=f"q{i}", 
            question=f"Question {i}", 
            options=[QuizOption(id="a", text="A"), QuizOption(id="b", text="B"), QuizOption(id="c", text="C"), QuizOption(id="d", text="D")],
            correct_option_id="a",
            explanation=f"Exp {i}",
            evidence_page_num=1,
            evidence_snippet=f"Snippet {i}"
        ) for i in range(5)
    ])
    mock_generate.return_value = mock_quiz
    
    # Execute
    req = QuizGenerationRequest(document_id="doc123", language="English")
    res = quiz_service.generate_quiz(req)
    
    # Assert
    assert len(res.questions) == 5
    assert not hasattr(res.questions[0], 'correct_option_id') # Should be stripped
    assert quiz_service._quiz_store["doc123"] == mock_quiz

def test_evaluate_quiz(quiz_service):
    # Setup
    mock_quiz = QuizStoreModel(questions=[
        QuizQuestionKey(
            id=f"q{i}", 
            question=f"Question {i}", 
            options=[QuizOption(id="a", text="A")],
            correct_option_id="a",
            explanation=f"Exp {i}",
            evidence_page_num=1,
            evidence_snippet=f"Snippet {i}"
        ) for i in range(5)
    ])
    quiz_service._quiz_store["doc123"] = mock_quiz
    
    # Execute - 3 correct, 2 incorrect
    answers = {"q0": "a", "q1": "a", "q2": "a", "q3": "b", "q4": "b"}
    req = QuizSubmissionRequest(document_id="doc123", answers=answers)
    res = quiz_service.evaluate_quiz(req)
    
    # Assert
    assert res.score == 3
    assert res.total == 5
    assert len(res.results) == 5
    assert res.results[0].is_correct == True
    assert res.results[3].is_correct == False
    assert res.results[3].explanation == "Exp 3"
