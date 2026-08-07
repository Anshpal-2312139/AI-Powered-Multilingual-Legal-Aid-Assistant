"""
Phase 12: OCR Fallback Test
Generates a truly scanned (image-only) PDF and tests the upload & extraction pipeline.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import urllib.request
import urllib.error
import json
import os
import time
from PIL import Image, ImageDraw, ImageFont

BASE_URL = "http://127.0.0.1:8000/api"

def make_scanned_pdf(output_path):
    """Creates a PDF that contains only an image with text (no text layer)."""
    # Create a white image
    img = Image.new('RGB', (800, 1000), color='white')
    d = ImageDraw.Draw(img)
    
    # Try to load a font, otherwise use default
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    
    text = """
SCANNED RENTAL AGREEMENT

This is a test document to verify the OCR fallback.
Because this document was generated as a pure image, 
standard PDF text extraction will fail to read it.

Tenant: OCR Tester
Landlord: The System

1. The OCR system must read this text.
2. The AI must answer questions about this text.
3. The ocr_used flag must be True.
"""
    d.text((50, 50), text, fill=(0, 0, 0), font=font)
    
    # Save as PDF
    img.save(output_path, "PDF", resolution=100.0)

def upload_pdf(pdf_path):
    boundary = "UploadBoundary12345"
    filename = os.path.basename(pdf_path)
    with open(pdf_path, "rb") as f:
        file_data = f.read()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/documents",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def post_json(path, data, timeout=120):
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

print("Generating scanned PDF...")
pdf_path = "scanned_test.pdf"
make_scanned_pdf(pdf_path)

print("Uploading scanned PDF...")
try:
    upload_res = upload_pdf(pdf_path)
    doc_id = upload_res.get("document_id")
    print(f"Uploaded successfully. Document ID: {doc_id}")
    
    print("\nWaiting for extraction (OCR takes a few seconds)...")
    time.sleep(2)
    
    ext_res = post_json(f"/documents/{doc_id}/extract", {})
    ocr_used = ext_res.get("ocr_used")
    pages = ext_res.get("pages", [])
    text = pages[0].get("text", "") if pages else ""
    
    print(f"Extraction Status: {ext_res.get('extraction_status')}")
    print(f"OCR Used: {ocr_used}")
    print(f"Extracted Text:\n---\n{text}\n---")
    
    if not ocr_used:
        print("[FAIL] OCR was not flagged as used.")
    elif "SCANNED RENTAL AGREEMENT" not in text:
        print("[FAIL] OCR text extraction failed or was incomplete.")
    else:
        print("[PASS] OCR fallback worked successfully!")
        
    print("\nTesting AI Chat integration...")
    chat_res = post_json("/assistant/chat", {
        "document_id": doc_id,
        "mode": "ask",
        "query": "Who is the tenant?",
        "language": "English"
    })
    print(f"AI Answer: {chat_res.get('answer')}")
    
except Exception as e:
    print(f"Error: {e}")
finally:
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
