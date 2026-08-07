import pytest
from unittest.mock import patch, MagicMock
from app.services.assistant_service import AssistantService
from app.api.schemas.assistant import AssistantRequest

@pytest.fixture
def assistant():
    return AssistantService()

@pytest.fixture
def mock_extraction():
    with patch("app.services.assistant_service.extraction_store") as mock:
        yield mock

@pytest.fixture
def mock_llm():
    with patch("app.services.assistant_service._call_ollama") as mock:
        yield mock

def test_ask_mode(assistant, mock_extraction, mock_llm):
    # Setup
    extraction_instance = MagicMock()
    mock_extraction.load.return_value = extraction_instance
    page_mock = MagicMock(page_number=1, text="The rent is $1000 per month.", has_text=True)
    extraction_instance.pages = [page_mock]
    mock_llm.return_value = "The rent is $1000."
    
    # Execute
    req = AssistantRequest(document_id="doc123", mode="ask", query="What is the rent?")
    res = assistant.process_query(req)
    
    # Assert
    assert res.mode == "ask"
    assert res.answer == "The rent is $1000."
    assert len(res.sources) == 1
    assert res.sources[0].page_num == 1

def test_guide_mode(assistant, mock_extraction, mock_llm):
    # Setup
    extraction_instance = MagicMock()
    mock_extraction.load.return_value = extraction_instance
    page_mock = MagicMock(page_number=2, text="Confidentiality agreement context summary obligations.", has_text=True)
    extraction_instance.pages = [page_mock]
    mock_llm.return_value = "## Guide\nThis is a confidentiality agreement."
    
    # Execute
    req = AssistantRequest(document_id="doc123", mode="guide", query="")
    res = assistant.process_query(req)
    
    # Assert
    assert res.mode == "guide"
    assert "Guide" in res.answer

def test_show_mode(assistant, mock_extraction):
    # Setup
    extraction_instance = MagicMock()
    mock_extraction.load.return_value = extraction_instance
    page_mock = MagicMock(page_number=3, text="The term of this agreement is 5 years.", has_text=True)
    extraction_instance.pages = [page_mock]
    
    # Execute
    req = AssistantRequest(document_id="doc123", mode="show", query="term of agreement")
    res = assistant.process_query(req)
    
    # Assert
    assert res.mode == "show"
    assert len(res.sources) == 1
    assert res.sources[0].page_num == 3
    
def test_invalid_mode(assistant, mock_extraction):
    extraction_instance = MagicMock()
    mock_extraction.load.return_value = extraction_instance
    req = AssistantRequest(document_id="doc123", mode="invalid", query="test")
    with pytest.raises(ValueError, match="Unknown mode: invalid"):
        assistant.process_query(req)
