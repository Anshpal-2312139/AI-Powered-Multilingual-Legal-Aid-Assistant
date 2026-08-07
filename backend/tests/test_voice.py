import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.voice_service import voice_service

client = TestClient(app)

def test_transcribe_endpoint_empty_file():
    # Attempt to send empty audio
    response = client.post(
        "/api/voice/transcribe",
        files={"audio": ("test.wav", b"", "audio/wav")}
    )
    assert response.status_code == 400
    assert "Empty audio file" in response.json()["detail"]

def test_synthesize_endpoint_empty_text():
    response = client.post(
        "/api/voice/synthesize",
        json={"text": "", "language": "English"}
    )
    assert response.status_code == 400
    assert "Empty text" in response.json()["detail"]

@pytest.mark.anyio
async def test_synthesize_endpoint_success(mocker):
    # Mock the service to avoid calling edge-tts during tests
    mock_synthesize = mocker.patch.object(
        voice_service, "synthesize_speech", return_value=b"mock_audio_data"
    )
    
    with client:
        response = client.post(
            "/api/voice/synthesize",
            json={"text": "Hello world", "language": "English"}
        )
    
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.content == b"mock_audio_data"
    mock_synthesize.assert_called_once_with("Hello world", "English")

@pytest.mark.anyio
async def test_transcribe_endpoint_success(mocker):
    # Mock the faster-whisper call
    mock_transcribe = mocker.patch.object(
        voice_service, "transcribe_audio", return_value=("Hello world", "en")
    )
    
    with client:
        response = client.post(
            "/api/voice/transcribe",
            files={"audio": ("test.wav", b"dummy_audio_bytes", "audio/wav")}
        )
    
    assert response.status_code == 200
    assert response.json()["text"] == "Hello world"
    assert response.json()["language"] == "en"
    mock_transcribe.assert_called_once()
