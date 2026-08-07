import urllib.request, json, sys

tests = [
    ("Tamil", "காப்பீடு எப்போது செலுத்தப்படும்?"),
    ("Hindi", "यह मुकदमा कब तक चलेगा?"),
    ("English", "What are my legal rights in this case?"),
]

for lang, text in tests:
    data = json.dumps({"text": text, "language": lang}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/voice/synthesize",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            result = r.read()
            print(f"[OK] {lang}: {len(result)} bytes")
    except Exception as e:
        print(f"[FAIL] {lang}: {e}")
