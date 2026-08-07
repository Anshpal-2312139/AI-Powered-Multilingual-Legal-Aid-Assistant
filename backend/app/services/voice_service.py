import logging
import asyncio
import io
from edge_tts import Communicate
from faster_whisper import WhisperModel
import tempfile
import os

logger = logging.getLogger(__name__)

class VoiceService:
    def __init__(self):
        # We lazy load the Whisper model
        self.stt_model = None
        self.model_size = "tiny" # Or base. Keeping it tiny for speed on CPU/Local setups.
        
        # We use edge-tts which maps standard languages to specific voices
        self.tts_voices = {
            "English": "en-US-AriaNeural",
            "Hindi": "hi-IN-SwaraNeural",
            "Tamil": "ta-IN-PallaviNeural",
            "Telugu": "te-IN-ShrutiNeural",
            "Bengali": "bn-IN-TanishaaNeural",
            "Marathi": "mr-IN-AarohiNeural"
        }

    def _load_stt_model(self):
        if self.stt_model is None:
            logger.info(f"Loading faster-whisper model ({self.model_size})...")
            # Using compute_type="int8" is safer across CPUs and older GPUs.
            self.stt_model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            logger.info("faster-whisper model loaded successfully.")

    async def transcribe_audio(self, audio_bytes: bytes) -> tuple[str, str]:
        """
        Transcribes the uploaded audio bytes to text using faster-whisper.
        Returns: (transcribed_text, detected_language)
        """
        self._load_stt_model()
        
        # faster-whisper needs a file path or file-like object. We'll use a temp file.
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_path = tmp_file.name

        try:
            segments, info = self.stt_model.transcribe(tmp_path, beam_size=5)
            # Generator must be consumed
            transcript = " ".join([segment.text for segment in segments]).strip()
            return transcript, info.language
        except Exception as e:
            logger.error(f"Error during transcription: {e}")
            raise e
        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    async def synthesize_speech(self, text: str, language: str) -> bytes:
        """
        Synthesizes text into speech using edge-tts.
        Returns the raw audio bytes (mp3 format by default).
        """
        voice = self.tts_voices.get(language, "en-US-AriaNeural")
        
        # Clean markdown symbols for better speech output
        import re
        clean_text = re.sub(r'[=*#~_>-]', '', text)
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        communicate = Communicate(clean_text, voice)
        audio_data = b""
        
        # edge-tts generates async streams
        try:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data
        except Exception as e:
            logger.error(f"Error during speech synthesis: {e}")
            raise e

voice_service = VoiceService()
