import os
import sys
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Tuple
import re

BASE_URL = "http://127.0.0.1:8000/api"

@dataclass
class Metrics:
    classification_correct: int = 0
    classification_total: int = 0
    
    party_extracted_correct: int = 0
    party_extracted_total: int = 0
    
    date_extracted_correct: int = 0
    date_extracted_total: int = 0
    
    recall_at_k_hits: int = 0
    recall_at_k_total: int = 0
    
    citation_correct: int = 0
    citation_total: int = 0
    
    translation_preserved: int = 0
    translation_total: int = 0
    
    mcq_valid: int = 0
    mcq_total: int = 0
    
    latencies: Dict[str, List[float]] = field(default_factory=dict)
    
    def record_latency(self, endpoint: str, latency: float):
        if endpoint not in self.latencies:
            self.latencies[endpoint] = []
        self.latencies[endpoint].append(latency)

metrics = Metrics()
results_log = []

def log_result(test_name: str, passed: bool, details: str = ""):
    status = "[PASS]" if passed else "[FAIL]"
    msg = f"{status} {test_name}"
    if details:
        msg += f"\n      -> {details}"
    print(msg)
    results_log.append({
        "test": test_name,
        "passed": passed,
        "details": details
    })

def make_request(method: str, path: str, data: dict = None, is_multipart=False, file_data=None, filename=None, timeout=300):
    url = f"{BASE_URL}{path}"
    start_time = time.time()
    
    if is_multipart:
        boundary = "UploadBoundary12345"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")
        
        req = urllib.request.Request(url, data=body, method=method, headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        })
    else:
        req = urllib.request.Request(url, method=method)
        if data is not None:
            req.data = json.dumps(data).encode("utf-8")
            req.add_header("Content-Type", "application/json; charset=utf-8")
            
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res_data = r.read()
            latency = time.time() - start_time
            metrics.record_latency(path.split('/')[1] if '/' in path else path, latency)
            try:
                return json.loads(res_data.decode("utf-8")), r.status
            except:
                return res_data, r.status
    except urllib.error.HTTPError as e:
        latency = time.time() - start_time
        metrics.record_latency(path.split('/')[1] if '/' in path else path, latency)
        try:
            return json.loads(e.read().decode("utf-8")), e.code
        except:
            return {"error": str(e)}, e.code
    except Exception as e:
        return {"error": str(e)}, 500

def create_pdf(text_content: str, output_path: str):
    """Creates a simple PDF."""
    pdf_text = text_content.encode("latin-1", errors="replace").decode("latin-1")
    objects = []
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    objects.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n")
    
    lines = text_content.split('\n')
    stream_lines = ["BT", "/F1 11 Tf", "50 742 Td", "14 TL"]
    for line in lines:
        safe_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", errors="replace").decode("latin-1")
        stream_lines.append(f"({safe_line}) Tj T*")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1")
    obj4 = f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\nendobj\n"
    objects.append(obj4)
    objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    
    header = b"%PDF-1.4\n"
    body = b""
    offsets = []
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body += obj
        pos += len(obj)
    
    xref_pos = pos + len(header)
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        xref += f"{len(header) + off:010d} 00000 n \n"
    
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    
    with open(output_path, "wb") as f:
        f.write(header + body + xref.encode() + trailer.encode())

def create_multi_page_pdf(pages_text: List[str], output_path: str):
    """Creates a multi-page PDF."""
    objects = []
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    
    page_ids = []
    for i in range(len(pages_text)):
        page_ids.append(f"{3 + i*2} 0 R")
        
    kids_str = "[ " + " ".join(page_ids) + " ]"
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids {kids_str} /Count {len(pages_text)} >>\nendobj\n".encode())
    
    font_id = 3 + len(pages_text)*2
    
    for i, text in enumerate(pages_text):
        page_obj_id = 3 + i*2
        content_obj_id = 4 + i*2
        objects.append(f"{page_obj_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_obj_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>\nendobj\n".encode())
        
        lines = text.split('\n')
        stream_lines = ["BT", "/F1 11 Tf", "50 742 Td", "14 TL"]
        for line in lines:
            safe_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", errors="replace").decode("latin-1")
            stream_lines.append(f"({safe_line}) Tj T*")
        stream_lines.append("ET")
        stream = "\n".join(stream_lines).encode("latin-1")
        obj4 = f"{content_obj_id} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\nendobj\n"
        objects.append(obj4)
        
    objects.append(f"{font_id} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n".encode())
    
    header = b"%PDF-1.4\n"
    body = b""
    offsets = []
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body += obj
        pos += len(obj)
    
    xref_pos = pos + len(header)
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        xref += f"{len(header) + off:010d} 00000 n \n"
    
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    
    with open(output_path, "wb") as f:
        f.write(header + body + xref.encode() + trailer.encode())


def create_ocr_pdf(text_content: str, output_path: str):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (800, 1000), color='white')
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    d.text((50, 50), text_content, fill=(0,0,0), font=font)
    img.save(output_path, "PDF", resolution=100.0)

# Ground Truth Datasets
DOCS = {
    "rental": {
        "text": "RENTAL AGREEMENT\n\nDate: 2024-01-01\nLandlord: John Smith\nTenant: Priya Sharma\n\nThe tenant agrees to pay Rs 25000 per month.",
        "truth": {
            "class": "Rental Agreement",
            "parties": ["John Smith", "Priya Sharma"],
            "dates": ["2024-01-01"]
        }
    },
    "nda": {
        "text": "NON-DISCLOSURE AGREEMENT\n\nEffective Date: October 15, 2023\nDisclosing Party: TechCorp Inc.\nReceiving Party: Startup LLC\n\nConfidentiality obligations last for 5 years.",
        "truth": {
            "class": "Non-Disclosure Agreement",
            "parties": ["TechCorp Inc.", "Startup LLC"],
            "dates": ["October 15, 2023"]
        }
    },
    "employment": {
        "text": "EMPLOYMENT CONTRACT\n\nStart Date: 2024-03-01\nEmployer: Global Solutions Ltd.\nEmployee: Ramesh Kumar\n\nSalary is 1,200,000 INR per annum.",
        "truth": {
            "class": "Employment Contract",
            "parties": ["Global Solutions Ltd.", "Ramesh Kumar"],
            "dates": ["2024-03-01"]
        }
    }
}

def main():
    print("="*60)
    print("PHASE 13: END-TO-END EVALUATION")
    print("="*60)
    
    docs_uploaded = {}
    
    # 1. Document Upload & Extraction
    print("\n--- 1. Testing Document Upload & Extraction ---")
    for key, data in DOCS.items():
        pdf_path = f"test_{key}.pdf"
        create_pdf(data["text"], pdf_path)
        with open(pdf_path, "rb") as f:
            res, code = make_request("POST", "/documents", is_multipart=True, file_data=f.read(), filename=pdf_path)
        if code == 201:
            docs_uploaded[key] = res["document_id"]
            log_result(f"Upload {key}", True)
        else:
            log_result(f"Upload {key}", False, str(res))
            
        # Extract
        res, code = make_request("POST", f"/documents/{docs_uploaded[key]}/extract", data={})
        if code == 200 and res["extraction_status"] == "success":
            log_result(f"Extract {key}", True)
        else:
            log_result(f"Extract {key}", False, str(res))

    # Error handling test
    res, code = make_request("POST", "/documents", is_multipart=True, file_data=b"not a pdf", filename="test.txt")
    log_result("Error Handling (Invalid File)", code == 415, f"Expected 415, got {code}")

    # 2. OCR Fallback
    print("\n--- 2. Testing OCR Fallback ---")
    ocr_path = "test_ocr.pdf"
    ocr_text = "SCANNED RENTAL AGREEMENT\n\nThis is a test document to verify the OCR fallback.\nBecause this document was generated as a pure image, standard PDF text extraction will fail to read it.\n\nTenant: OCR Tester\nLandlord: The System\n\n1. The OCR system must read this text.\n2. The AI must answer questions about this text.\n3. The ocr_used flag must be True."
    create_ocr_pdf(ocr_text, ocr_path)
    with open(ocr_path, "rb") as f:
        res, code = make_request("POST", "/documents", is_multipart=True, file_data=f.read(), filename=ocr_path)
    ocr_doc_id = res["document_id"]
    res, code = make_request("POST", f"/documents/{ocr_doc_id}/extract", data={})
    ocr_used = res.get("ocr_used", False)
    log_result("OCR Fallback Detection", ocr_used, "OCR was used: " + str(ocr_used))

    # 3. Document Analysis & Extraction Metrics
    print("\n--- 3. Testing Classification & Entity Extraction ---")
    analysis_results = {}
    for key, doc_id in docs_uploaded.items():
        res, code = make_request("POST", f"/documents/{doc_id}/analyze", data={"language": "English"})
        if code != 200:
            log_result(f"Analyze {key}", False, str(res))
            continue
            
        truth = DOCS[key]["truth"]
        predicted_class = res.get("document_type", "").lower()
        
        # Classification metric
        metrics.classification_total += 1
        if truth["class"].lower() in predicted_class or predicted_class in truth["class"].lower():
            metrics.classification_correct += 1
            log_result(f"Classify {key}", True, f"Got {predicted_class}")
        else:
            log_result(f"Classify {key}", False, f"Expected {truth['class']}, got {predicted_class}")
            
        # Entities metric (Dates)
        extracted_text = json.dumps(res).lower()
        metrics.date_extracted_total += len(truth["dates"])
        for date in truth["dates"]:
            if date.lower() in extracted_text:
                metrics.date_extracted_correct += 1
        
        metrics.party_extracted_total += len(truth["parties"])
        for party in truth["parties"]:
            if party.lower() in extracted_text:
                metrics.party_extracted_correct += 1
                
        analysis_results[key] = res

    # 4. Retrieval & RAG Relevance (Recall@K)
    print("\n--- 4. Testing Retrieval & RAG Relevance ---")
    retrieval_pages = ["Page 1 junk"] * 7
    retrieval_pages.append("Page 8 SECRET: The magic codeword is ALBATROSS.")
    retrieval_pages.extend(["Page 9 junk", "Page 10 junk"])
    
    create_multi_page_pdf(retrieval_pages, "test_retrieval.pdf")
    with open("test_retrieval.pdf", "rb") as f:
        res, code = make_request("POST", "/documents", is_multipart=True, file_data=f.read(), filename="test_retrieval.pdf")
    ret_doc_id = res["document_id"]
    make_request("POST", f"/documents/{ret_doc_id}/extract", data={})
    
    # Analyze to index chunks
    make_request("POST", f"/documents/{ret_doc_id}/analyze", data={"language": "English"})
    
    # Ask a question to trigger retrieval
    res, code = make_request("POST", "/assistant/chat", data={"document_id": ret_doc_id, "mode": "ask", "query": "What is the magic codeword?", "language": "English"})
    
    metrics.recall_at_k_total += 1
    metrics.citation_total += 1
    
    if code == 200:
        ans = res.get("answer", "")
        sources = res.get("sources", [])
        
        if "ALBATROSS" in ans:
            log_result("RAG Relevance", True, "Model answered correctly using context")
        else:
            log_result("RAG Relevance", False, f"Model missed context: {ans}")
            
        page_8_retrieved = any(c.get("page_num") == 8 for c in sources)
        if page_8_retrieved:
            metrics.recall_at_k_hits += 1
            log_result("Recall@K", True, "Page 8 chunk retrieved successfully")
        else:
            log_result("Recall@K", False, "Page 8 chunk not retrieved")
            
        if len(sources) > 0:
            metrics.citation_correct += 1
            log_result("Citation Correctness", True, f"{len(sources)} sources provided")
        else:
            log_result("Citation Correctness", False, "No sources provided")
    else:
        log_result("Retrieval Test", False, str(res))

    # 5. Translation Preservation
    print("\n--- 5. Testing Translation Preservation ---")
    res, code = make_request("POST", f"/documents/{docs_uploaded['rental']}/analyze", data={"language": "Hindi"})
    metrics.translation_total += 1
    if code == 200:
        txt = json.dumps(res)
        # 25000 is the rent amount. Translation must not alter it.
        if "25000" in txt or "25,000" in txt:
            metrics.translation_preserved += 1
            log_result("Translation Preservation", True, "Number 25000 preserved")
        else:
            log_result("Translation Preservation", False, "Number 25000 was lost in translation")
            
    # 6. MCQ Evaluation
    print("\n--- 6. Testing MCQ Generation ---")
    res, code = make_request("POST", "/quiz/generate", data={"document_id": docs_uploaded['rental'], "language": "English"})
    metrics.mcq_total += 1
    if code == 200:
        qs = res.get("questions", [])
        if len(qs) > 0:
            q = qs[0]
            if len(q.get("options", [])) == 4 and "id" in q:
                metrics.mcq_valid += 1
                log_result("MCQ Validity", True, "4 options, valid id")
            else:
                log_result("MCQ Validity", False, "Invalid MCQ format")
                
            # Test evaluation (guess the first option)
            ev_res, ev_code = make_request("POST", "/quiz/evaluate", data={
                "document_id": docs_uploaded['rental'],
                "answers": {q["id"]: q["options"][0]["id"]}
            })
            if ev_code == 200 and "results" in ev_res:
                log_result("MCQ Evaluation", True, "Answer evaluated properly")
            else:
                log_result("MCQ Evaluation", False, "Evaluation failed")
        else:
            log_result("MCQ Generation", False, "No questions returned")
            
    # 7. Lawyer Questions
    print("\n--- 7. Testing Lawyer Questions ---")
    res, code = make_request("POST", "/lawyer-questions/generate", data={"document_id": docs_uploaded['rental'], "language": "English"})
    if code == 200 and len(res.get("groups", [])) > 0:
        log_result("Lawyer Questions", True, "Generated groups successfully")
    else:
        log_result("Lawyer Questions", False, "Failed to generate")

    # 8. Voice Synthesis
    print("\n--- 8. Testing Voice Synthesis ---")
    res, code = make_request("POST", "/voice/synthesize", data={"text": "Test voice", "language": "English"})
    if code == 200 and isinstance(res, bytes) and len(res) > 0:
        log_result("Voice Synthesis", True, f"Generated {len(res)} bytes")
    else:
        log_result("Voice Synthesis", False, str(res)[:100])

    # Print Final Report
    print("\n" + "="*60)
    print("FINAL EVALUATION REPORT")
    print("="*60)
    
    total_tests = len(results_log)
    passed_tests = sum(1 for r in results_log if r["passed"])
    
    report = f"""# Legal Aid Assistant - Evaluation Report

## System Metrics
- **Classification Accuracy**: {metrics.classification_correct}/{metrics.classification_total} ({(metrics.classification_correct/metrics.classification_total*100) if metrics.classification_total else 0:.1f}%)
- **Entity Extraction Precision/Recall**: 
  - Dates: {metrics.date_extracted_correct}/{metrics.date_extracted_total}
  - Parties: {metrics.party_extracted_correct}/{metrics.party_extracted_total}
- **Retrieval Recall@K**: {metrics.recall_at_k_hits}/{metrics.recall_at_k_total}
- **Citation Correctness**: {metrics.citation_correct}/{metrics.citation_total}
- **Translation Preservation**: {metrics.translation_preserved}/{metrics.translation_total}
- **MCQ Validity**: {metrics.mcq_valid}/{metrics.mcq_total}

## Average Latencies (Seconds)
"""
    for endpoint, times in metrics.latencies.items():
        avg = sum(times)/len(times)
        report += f"- **{endpoint}**: {avg:.2f}s\n"

    report += f"\n## Test Summary\n- Passed: {passed_tests}/{total_tests}\n\n"
    
    with open("evaluation_report.md", "w") as f:
        f.write(report)
        
    print(report)
    print("Report saved to evaluation_report.md")

if __name__ == "__main__":
    main()
