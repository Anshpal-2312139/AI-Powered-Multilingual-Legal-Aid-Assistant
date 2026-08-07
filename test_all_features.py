"""
Comprehensive test script for all 11 features of Legal Aid Assistant
Uses correct API endpoints discovered from /openapi.json
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import urllib.request
import urllib.error
import json
import os
import time
import struct

BASE_URL = "http://127.0.0.1:8000/api"
PASS = "[PASS]"
FAIL = "[FAIL]"
results = []

def post_json(path, data, timeout=120):
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def get_json(path):
    req = urllib.request.Request(f"{BASE_URL}{path}")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

def post_raw(path, data, timeout=30):
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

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

def make_minimal_pdf(text_content, output_path):
    """Create a minimal valid PDF containing the given text."""
    # Minimal PDF structure
    pdf_text = text_content.encode("latin-1", errors="replace").decode("latin-1")
    
    objects = []
    
    # Object 1: Catalog
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    
    # Object 2: Pages
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    
    # Object 3: Page
    objects.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n")
    
    # Object 4: Content stream
    lines = text_content.split('\n')
    stream_lines = ["BT", "/F1 11 Tf", "50 742 Td", "14 TL"]
    for line in lines[:50]:  # limit to 50 lines
        safe_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", errors="replace").decode("latin-1")
        stream_lines.append(f"({safe_line}) Tj T*")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1")
    obj4 = f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\nendobj\n"
    objects.append(obj4)
    
    # Object 5: Font
    objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    
    # Build PDF
    header = b"%PDF-1.4\n"
    body = b""
    offsets = []
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body += obj
        pos += len(obj)
    
    # Cross-reference table
    xref_pos = pos + len(header)
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        xref += f"{len(header) + off:010d} 00000 n \n"
    
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    
    with open(output_path, "wb") as f:
        f.write(header + body + xref.encode() + trailer.encode())

def log(status, feature, detail=""):
    icon = PASS if status else FAIL
    msg = f"{icon} {feature}"
    if detail:
        detail_short = detail[:100] + ("..." if len(detail) > 100 else "")
        msg += f"\n        => {detail_short}"
    print(msg)
    results.append((status, feature))

# ─────────────────────────────────────────────────────────────────
print("\n" + "="*65)
print("  LEGAL AID ASSISTANT - COMPREHENSIVE FEATURE TEST (1-11)")
print("="*65 + "\n")

# Feature 1: Health check
print("Testing Feature 1: Health Check...")
try:
    data = get_json("/health")
    log(data.get("status") == "healthy", "Feature 1: Health Check", f"status={data.get('status')}")
except Exception as e:
    log(False, "Feature 1: Health Check", str(e))

# Feature 2: Document Upload (PDF only)
print("\nTesting Feature 2: Document Upload...")
DOC_ID = None
PDF_PATH = "test_rental_agreement.pdf"

# Create a real minimal PDF
legal_text = """RENTAL AGREEMENT

This Rental Agreement is entered into on January 1, 2024, between:
Landlord: John Smith (Owner)
Tenant: Priya Sharma (Tenant)

PROPERTY: Flat 4B, Green Residency, Chennai, Tamil Nadu 600001

TERMS AND CONDITIONS:
1. RENT: The monthly rent is Rs. 25,000, payable on the 1st of each month.
2. SECURITY DEPOSIT: A deposit of Rs. 75,000 is collected upfront.
3. LEASE DURATION: This agreement is valid for 11 months from January 1, 2024.
4. NOTICE PERIOD: Either party must give 2 months written notice before vacating.
5. MAINTENANCE: Tenant is responsible for minor repairs under Rs. 500.
6. SUBLETTING: Tenant may NOT sublet the property without written consent.
7. EVICTION: Failure to pay rent for 2 consecutive months leads to eviction.
8. DISPUTE RESOLUTION: Disputes shall be resolved under Indian Arbitration Act 1996.

GOVERNING LAW:
This agreement is governed by the Indian Contract Act 1872 and
Transfer of Property Act 1882.

Both parties have read and understood the terms above.
Signed on January 1, 2024.
"""

make_minimal_pdf(legal_text, PDF_PATH)

try:
    data = upload_pdf(PDF_PATH)
    DOC_ID = data.get("document_id")
    log(bool(DOC_ID), "Feature 2: Document Upload", f"document_id={DOC_ID}, status={data.get('status')}")
except Exception as e:
    log(False, "Feature 2: Document Upload", str(e))

# Feature 3: Text Extraction
if DOC_ID:
    print(f"\nTesting Feature 3: Text Extraction (doc_id={DOC_ID})...")
    try:
        data = post_json(f"/documents/{DOC_ID}/extract", {}, timeout=60)
        pages = data.get("pages", [])
        log(len(pages) > 0, "Feature 3: Text Extraction", f"{len(pages)} pages extracted")
    except Exception as e:
        log(False, "Feature 3: Text Extraction", str(e))

# Feature 4: Document Analysis (English)
ANALYSIS = None
if DOC_ID:
    print("\nTesting Feature 4: Document Analysis (English)...")
    try:
        data = post_json(f"/documents/{DOC_ID}/analyze", {"language": "English"}, timeout=180)
        summary = data.get("short_summary", "")
        log(bool(summary), "Feature 4: Document Analysis (English)", summary)
        ANALYSIS = data
    except Exception as e:
        log(False, "Feature 4: Document Analysis (English)", str(e))

# Feature 5: Document Analysis (Hindi)
if DOC_ID:
    print("\nTesting Feature 5: Document Analysis (Hindi)...")
    try:
        data = post_json(f"/documents/{DOC_ID}/analyze", {"language": "Hindi"}, timeout=300)
        summary = data.get("short_summary", "")
        log(bool(summary), "Feature 5: Document Analysis (Hindi)", summary)
    except Exception as e:
        log(False, "Feature 5: Document Analysis (Hindi)", str(e))

# Feature 6: Document Analysis (Tamil)
if DOC_ID:
    print("\nTesting Feature 6: Document Analysis (Tamil)...")
    try:
        data = post_json(f"/documents/{DOC_ID}/analyze", {"language": "Tamil"}, timeout=300)
        summary = data.get("short_summary", "")
        log(bool(summary), "Feature 6: Document Analysis (Tamil)", summary)
    except Exception as e:
        log(False, "Feature 6: Document Analysis (Tamil)", str(e))

# Feature 7: AI Legal Assistant
if DOC_ID:
    print("\nTesting Feature 7: AI Legal Assistant Chat...")
    try:
        data = post_json("/assistant/chat", {
            "document_id": DOC_ID,
            "question": "What are the main obligations in this rental agreement?",
            "language": "English"
        }, timeout=180)
        answer = data.get("answer", "")
        log(bool(answer), "Feature 7: AI Legal Assistant (English)", answer)
    except Exception as e:
        log(False, "Feature 7: AI Legal Assistant (English)", str(e))

# Feature 8: AI Assistant (Hindi)
if DOC_ID:
    print("\nTesting Feature 8: AI Assistant (Hindi)...")
    try:
        data = post_json("/assistant/chat", {
            "document_id": DOC_ID,
            "question": "Is sublet allowed in this agreement?",
            "language": "Hindi"
        }, timeout=180)
        answer = data.get("answer", "")
        log(bool(answer), "Feature 8: AI Legal Assistant (Hindi)", answer)
    except Exception as e:
        log(False, "Feature 8: AI Legal Assistant (Hindi)", str(e))

# Feature 9: Quiz Generation
if DOC_ID:
    print("\nTesting Feature 9: Quiz Generation...")
    try:
        data = post_json("/quiz/generate", {"document_id": DOC_ID, "language": "English"}, timeout=180)
        questions = data.get("questions", [])
        log(len(questions) > 0, "Feature 9: Quiz Generation", f"{len(questions)} questions generated")
    except Exception as e:
        log(False, "Feature 9: Quiz Generation", str(e))

# Feature 10: Lawyer Questions
if DOC_ID:
    print("\nTesting Feature 10: Lawyer Questions...")
    try:
        data = post_json("/lawyer-questions/generate", {"document_id": DOC_ID, "language": "English"}, timeout=180)
        groups = data.get("groups", [])
        log(len(groups) > 0, "Feature 10: Lawyer Questions", f"{len(groups)} groups generated")
    except Exception as e:
        log(False, "Feature 10: Lawyer Questions", str(e))

# Feature 11: Voice Synthesis - All Languages
print("\nTesting Feature 11: Voice Synthesis (All Languages)...")
voice_tests = [
    ("English", "What are my legal rights regarding the rent agreement?"),
    ("Hindi", "Is sublet allowed in this agreement?"),
    ("Tamil", "There are important deadlines in this contract."),
    ("Telugu", "What are the penalty clauses?"),
    ("Bengali", "What is the notice period?"),
    ("Marathi", "When is the rent due?"),
]
for lang, text in voice_tests:
    try:
        audio = post_raw("/voice/synthesize", {"text": text, "language": lang}, timeout=30)
        log(len(audio) > 1000, f"Feature 11: Voice ({lang})", f"{len(audio):,} bytes")
    except Exception as e:
        log(False, f"Feature 11: Voice ({lang})", str(e))

# Cleanup
try:
    os.remove(PDF_PATH)
except:
    pass

# Summary
total = len(results)
passed = sum(1 for ok, _ in results if ok)
failed = total - passed

print("\n" + "="*65)
print(f"  RESULTS: {passed}/{total} tests passed")
if failed > 0:
    print("\n  Failed tests:")
    for ok, name in results:
        if not ok:
            print(f"    {FAIL} {name}")
else:
    print("\n  All tests passed!")
print("="*65 + "\n")
