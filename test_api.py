import urllib.request
import json
url = "http://127.0.0.1:8000/api/voice/synthesize"
data = json.dumps({"text": "காப்பீடு எப்போது செலுத்தப்படும்?", "language": "Tamil"}).encode("utf-8")
req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req) as response:
        result = response.read()
        print("Success, bytes:", len(result))
except urllib.error.HTTPError as e:
    print("Failed:", e.code, e.read().decode("utf-8"))
