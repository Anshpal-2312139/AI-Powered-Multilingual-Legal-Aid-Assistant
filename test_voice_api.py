"""Test voice API with all languages - save as UTF-8 file to avoid encoding issues"""
import urllib.request
import json

tests = [
    ("Tamil", "காப்பீடு எப்போது செலுத்தப்படும்?"),
    ("Hindi", "यह मुकदमा कब तक चलेगा?"),
    ("English", "What are my legal rights in this case?"),
    ("Telugu", "మీ హక్కులు ఏమిటి?"),
    ("Bengali", "আমার আইনি অধিকার কী?"),
    ("Marathi", "माझे कायदेशीर हक्क काय आहेत?"),
]

for lang, text in tests:
    payload = json.dumps({"text": text, "language": lang}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/voice/synthesize",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            audio_bytes = r.read()
            print(f"[OK] {lang}: {len(audio_bytes)} bytes")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"[FAIL] {lang}: HTTP {e.code} - {body}")
    except Exception as e:
        print(f"[ERROR] {lang}: {e}")
