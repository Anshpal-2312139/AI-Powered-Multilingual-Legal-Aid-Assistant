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
        Synthesizes text into speech using gTTS.
        Returns the raw audio bytes (mp3 format).
        """
        # gTTS supports these language codes natively
        lang_codes = {
            "English": "en",
            "Hindi": "hi",
            "Tamil": "ta",
            "Telugu": "te",
            "Bengali": "bn",
            "Marathi": "mr"
        }
        gtts_lang = lang_codes.get(language, "en")
        
        # Clean only markdown formatting symbols - be careful NOT to strip Unicode letters
        # The `-` must be at start/end of character class or escaped to avoid range behavior
        import re
        clean_text = re.sub(r'[=*#~_>`\[\]|\\]', '', text)  # remove common markdown symbols
        clean_text = re.sub(r'-{2,}', ' ', clean_text)  # replace multi-dashes with space
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        import io
        from gtts import gTTS
        
        def synthesize_sync():
            tts = gTTS(text=clean_text, lang=gtts_lang, slow=False)
            fp = io.BytesIO()
            tts.write_to_fp(fp)
            return fp.getvalue()
            
        try:
            # Run the synchronous gTTS generation in a separate thread
            audio_data = await asyncio.to_thread(synthesize_sync)
            
            if not audio_data:
                raise Exception("No audio data received from gTTS.")
                
            return audio_data
        except Exception as e:
            logger.error(f"Error during speech synthesis (gTTS): {e}")
            raise e

voice_service = VoiceService()
