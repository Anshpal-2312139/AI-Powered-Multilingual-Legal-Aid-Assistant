import json
import httpx
from fastapi.testclient import TestClient
from app.main import app
import time

client = TestClient(app)

print("=== Starting Live Ollama Analysis Test ===")
print("Ensure Ollama is running and 'llama3.2' is downloaded.\n")

# 1. Upload
print("1. Uploading sample rental agreement...")
with open("sample_rental_agreement.pdf", "rb") as f:
    response = client.post("/api/documents", files={"file": ("sample_rental_agreement.pdf", f, "application/pdf")})

doc_id = response.json()["document_id"]
print(f"   Success! Document ID: {doc_id}")

# 2. Extract
print("\n2. Extracting text...")
extract_response = client.post(f"/api/documents/{doc_id}/extract")
print(f"   Extraction Status: {extract_response.json()['extraction_status']}")

# 3. Analyze
print("\n3. Running Ollama Analysis (this may take a few seconds depending on your hardware)...")
start_time = time.time()

try:
    analysis_response = client.post(f"/api/documents/{doc_id}/analyze")
    
    if analysis_response.status_code == 200:
        data = analysis_response.json()
        print(f"\n   Analysis complete in {time.time() - start_time:.2f} seconds!")
        print("\n=== RESULTS ===")
        print(f"Document Type: {data.get('document_type')}")
        print(f"Confidence: {data.get('classification_confidence')}")
        print(f"Summary: {data.get('short_summary')}")
        
        print("\nParties:")
        for p in data.get("parties", []):
            print(f"  - {p['fact']}")
            
        print("\nObligations:")
        for o in data.get("obligations", []):
            print(f"  - {o['fact']}")
            
        print("\nAttention Points:")
        for a in data.get("attention_points", []):
            print(f"  - {a}")
            
        print("\nRelevant Laws (RAG Grounded):")
        laws = data.get("relevant_laws", [])
        if not laws:
            print("  No specific laws found in ChromaDB context.")
        for l in laws:
            print(f"  - {l['legal_principle']}: {l['explanation']}")
            
    else:
        print(f"\n   Analysis failed with status {analysis_response.status_code}: {analysis_response.text}")
        
except httpx.ReadTimeout:
    print("\n   [TIMEOUT ERROR]: Ollama took too long to respond. This is common on CPUs for the first run.")
except Exception as e:
    print(f"\n   [ERROR]: {e}")
