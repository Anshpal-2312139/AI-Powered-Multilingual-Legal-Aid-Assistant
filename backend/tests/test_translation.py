import pytest
from app.services.translation_service import TranslationService
from app.api.schemas.analysis import DocumentAnalysisResponse

def test_translation_preserves_facts():
    # Arrange
    service = TranslationService()
    
    # We mock the _load_model and _translator to return a dummy translation 
    # to avoid downloading models during unit tests.
    service._translator = lambda text, src_lang, tgt_lang: [{"translation_text": f"TRANSLATED: {text}"}]
    
    mock_analysis = {
        "document_id": "123",
        "short_summary": "This is a summary.",
        "detailed_explanation": "This is a detailed explanation.",
        "allegations_or_issues": [
            {
                "fact": "Tenant did not pay.",
                "quote": "\"The tenant hasn't paid rent since March.\""
            }
        ],
        "important_dates": [
            {
                "fact": "Lease signed on Jan 1st.",
                "date": "2023-01-01"
            }
        ]
    }
    
    # Act
    translated = service.translate_analysis(mock_analysis, "Hindi")
    
    # Assert
    assert translated["short_summary"] == "TRANSLATED: This is a summary."
    assert translated["detailed_explanation"] == "TRANSLATED: This is a detailed explanation."
    
    # Ensure fact was translated but quote was preserved
    assert translated["allegations_or_issues"][0]["fact"] == "TRANSLATED: Tenant did not pay."
    assert translated["allegations_or_issues"][0]["quote"] == "\"The tenant hasn't paid rent since March.\""
    
    # Ensure important dates (not in the narrative translation list) are completely preserved
    assert translated["important_dates"][0]["fact"] == "Lease signed on Jan 1st."
    
def test_unsupported_language_fallback():
    service = TranslationService()
    service._translator = lambda text, src_lang, tgt_lang: [{"translation_text": f"TRANSLATED: {text}"}]
    
    mock_analysis = {"short_summary": "Hello"}
    
    # Act
    translated = service.translate_analysis(mock_analysis, "UnsupportedLang")
    
    # Assert (returns original)
    assert translated["short_summary"] == "Hello"

def test_english_fallback():
    service = TranslationService()
    service._translator = lambda text, src_lang, tgt_lang: [{"translation_text": f"TRANSLATED: {text}"}]
    
    mock_analysis = {"short_summary": "Hello"}
    
    # Act
    translated = service.translate_analysis(mock_analysis, "English")
    
    # Assert (returns original)
    assert translated["short_summary"] == "Hello"
