import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

@pytest.mark.anyio
def test_generate_lawyer_questions_not_found():
    # Test with a non-existent document
    response = client.post(
        "/api/lawyer-questions/generate",
        json={"document_id": "fake-doc-id", "language": "English"}
    )
    assert response.status_code == 404
    assert "No document context found" in response.json()["detail"]
