import json
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# 1. Upload the PDF
print("1. Uploading PDF...")
with open("sample_rental_agreement.pdf", "rb") as f:
    response = client.post("/api/documents", files={"file": ("sample_rental_agreement.pdf", f, "application/pdf")})

if response.status_code != 201:
    print("Upload failed:", response.text)
    exit(1)

doc_data = response.json()
doc_id = doc_data["document_id"]
print(f"Upload successful. Document ID: {doc_id}")

# 2. Extract Text
print("\n2. Extracting Text...")
extract_response = client.post(f"/api/documents/{doc_id}/extract")
if extract_response.status_code != 200:
    print("Extraction failed:", extract_response.text)
    exit(1)

result = extract_response.json()
print("Extraction successful!")
print(f"Total Pages: {result['total_pages']}")
print(f"Total Characters: {result['total_chars']}")
print(f"Status: {result['extraction_status']}")
print(f"OCR Required: {result['ocr_required']}")

print("\n--- Extracted Pages Preview ---")
for page in result['pages']:
    print(f"\n[Page {page['page_number']}] (Chars: {page['char_count']})")
    print(page['text'][:200] + "..." if len(page['text']) > 200 else page['text'])

print("\n--- Chunks preview ---")
for chunk in result['chunks']:
    print(f"\nChunk ID: {chunk['chunk_id']}")
    print(f"Page: {chunk['page_number']}")
    print(f"Start Char: {chunk['start_char']}")
    print(f"Text: {chunk['text'][:100]}...")

print("\nFinished manual verification script.")
