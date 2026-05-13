"""
Intelligent Document Extractor
Uses EasyOCR for text extraction + Ollama qwen3.5:2b for structured JSON parsing
Supports: Receipts, Invoices, Prescriptions, Diagnostic Reports
"""

import os
import json
import uuid
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional
import re

import requests


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


# ---- EasyOCR Setup (fallback) ----
import easyocr
reader = easyocr.Reader(['en'])

# ─── PaddleOCR Setup ──────────────────────────────────────────────────────────

# def get_ocr_engine():
#     """Initialize PaddleOCR engine (lazy-loaded)."""
#     try:
#         from paddleocr import PaddleOCR
#         ocr = PaddleOCR(
#             use_angle_cls=True,
#             lang="en"
#         )
#         logger.info("✅ PaddleOCR initialized successfully.")
#         return ocr
#     except ImportError:
#         logger.error("❌ PaddleOCR not installed. Run: pip install paddleocr paddlepaddle")
#         raise


def extract_text_with_easyocr(image_path: str) -> str:
    """Extract raw text from an image using EasyOCR."""
    # ocr = get_ocr_engine()
    # result = ocr.predict(image_path)

    # lines = []
    # if result and result[0]:
    #     for line in result[0]:
    #         if line and len(line) >= 2:
    #             text, confidence = line[1][0], line[1][1]
    #             if confidence > 0.5:
    #                 lines.append(text)

    # extracted_text = "\n".join(lines)
    # logger.info(f"📄 Extracted {len(lines)} text lines from {Path(image_path).name}")
    # return extracted_text
    results = reader.readtext(image_path)

    extracted_text = []

    for result in results:
        text = result[1]
        extracted_text.append(text)

    return "\n".join(extracted_text)


# ─── PDF Support ──────────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> str:
    """Convert PDF pages to images and extract text via EasyOCR."""
    try:
        from pdf2image import convert_from_path
        import tempfile

        logger.info(f"📑 Converting PDF to images: {Path(pdf_path).name}")
        pages = convert_from_path(pdf_path, dpi=200)

        all_text = []
        with tempfile.TemporaryDirectory() as tmp_dir:
            for i, page in enumerate(pages):
                img_path = os.path.join(tmp_dir, f"page_{i+1}.png")
                page.save(img_path, "PNG")
                page_text = extract_text_with_easyocr(img_path)
                all_text.append(f"--- Page {i+1} ---\n{page_text}")

        return "\n\n".join(all_text)

    except ImportError:
        logger.error("❌ pdf2image not installed. Run: pip install pdf2image")
        raise


# ─── Document Type Detection ──────────────────────────────────────────────────

DOC_TYPE_KEYWORDS = {
    "receipt": ["receipt", "thank you", "change", "cashier", "subtotal", "total", "tax", "store", "qty", "item", "purchase"],
    "invoice": ["invoice", "bill to", "ship to", "due date", "payment terms", "invoice #", "po number", "vendor", "client", "billed"],
    "prescription": ["rx", "prescription", "prescribed", "sig:", "dispense", "refill", "physician", "patient", "pharmacy", "mg", "tablet", "capsule", "dose"],
    "diagnostic_report": ["report", "laboratory", "test result", "diagnosis", "findings", "impression", "patient id", "specimen", "reference range", "normal", "abnormal", "pathology", "radiology", "mri", "ct scan", "x-ray", "blood", "urine", "hemoglobin", "glucose"],
}

def detect_document_type(text: str) -> str:
    """Detect document type from extracted text keywords."""
    text_lower = text.lower()
    scores = {}
    for doc_type, keywords in DOC_TYPE_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        scores[doc_type] = score

    best_type = max(scores, key=scores.get)
    if scores[best_type] == 0:
        return "general_document"

    logger.info(f"🔍 Detected document type: {best_type} (score: {scores[best_type]})")
    return best_type


# ─── LLM Prompts per Document Type ───────────────────────────────────────────

EXTRACTION_PROMPTS = {
   "receipt": """
Extract receipt information into JSON.

Return ONLY valid JSON.

Schema:
{
  "store_name": "",
  "date": "",
  "total": "",
  "tax": "",
  "items": []
}
""",

   "invoice": """
Extract invoice information into JSON.

Return ONLY valid JSON.

Schema:
{
  "invoice_number": "",
  "vendor": "",
  "date": "",
  "total": "",
  "items": []
}
""",

   "prescription": """
Extract prescription information into JSON.

Return ONLY valid JSON.

Schema:
{
  "patient_name": "",
  "doctor_name": "",
  "date": "",
  "medications": [],
  "diagnosis": ""
}
""",

    "diagnostic_report": """
    Extract diagnostic report information into valid JSON.

Return ONLY valid JSON.

Schema:
{
  "document_type": "diagnostic_report",
  "patient": {
    "name": "",
    "age": "",
    "gender": "",
    "dob": "",
    "patient_id": "",
    "ward": ""
  },
  "report_info": {
    "report_id": "",
    "report_date": "",
    "collection_date": "",
    "report_type": "",
    "lab_name": "",
    "lab_address": "",
    "lab_accreditation": ""
  },
  "referring_doctor": {
    "name": "",
    "specialty": "",
    "hospital": ""
  },
  "tests": [
    {
      "test_name": "",
      "result": "",
      "unit": "",
      "reference_range": "",
      "status": "normal/abnormal/critical",
      "notes": ""
    }
  ],
  "sections": {
    "clinical_history": "",
    "findings": "",
    "impression": "",
    "diagnosis": "",
    "recommendations": ""
  },
  "pathologist": {
    "name": "",
    "credentials": "",
    "signature_date": ""
  },
  "metadata": {
    "confidence": "high/medium/low",
    "notes": ""
  }
}""",

    "general_document": """You are a document data extraction expert. Extract ALL information from this document into valid JSON.

Return ONLY raw JSON (no markdown, no explanation). Use this exact schema:
{
  "document_type": "general_document",
  "title": "",
  "date": "",
  "parties_involved": [],
  "key_fields": {},
  "content_summary": "",
  "numerical_values": [],
  "metadata": {
    "confidence": "high/medium/low",
    "notes": ""
  }
}"""
}





# ─── Ollama LLM Integration ───────────────────────────────────────────────────

def call_ollama(prompt: str, text: str, model: str = "qwen3.5:2b") -> str:
    """Send extracted text to Ollama for structured JSON extraction."""
    try:
        import requests

        full_prompt = f"""
          {prompt}

          DOCUMENT TEXT:
          {text[:4000]}

          JSON OUTPUT:
          """

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": model,
                "prompt": full_prompt,
                "stream": False,
                "think": False,
                "options": {
                    "temperature": 0,
                    "top_p": 0.9,
                    "num_predict": 4096,
                }
            },
            timeout=1000
        )

        if response.status_code == 200:
            raw = response.json().get("response", "")
            logger.info(f"🤖 Ollama ({model}) responded with {len(raw)} chars")
            return raw
        else:
            logger.error(f"❌ Ollama error: HTTP {response.status_code}")
            raise ConnectionError(f"Ollama returned HTTP {response.status_code}: {response.text}")

    except ImportError:
        logger.error("❌ requests not installed. Run: pip install requests")
        raise


 # ─── Parse_json_from_llm ──────────────────────────────────────────

def parse_json_from_llm(raw_text: str) -> dict:
    """Safely parse JSON from LLM response, handling think-blocks and markdown."""

    clean = raw_text

    # strip <think>...</think> reasoning blocks emitted by qwen3.5
    clean = re.sub(r"<think>[\s\S]*?</think>", "", clean, flags=re.IGNORECASE).strip()

    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    clean = re.sub(r"```(?:json)?\s*", "", clean).strip()
    clean = clean.rstrip("`").strip()

    # Try direct parse first (fastest, handles clean responses)
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        pass


    json_match = re.search(r"\{[\s\S]*?\}", clean)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    # find the outermost balanced braces manually
    start = clean.find("{")
    if start != -1:
        depth = 0
        for i, ch in enumerate(clean[start:], start=start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(clean[start : i + 1])
                    except json.JSONDecodeError:
                        break  # malformed, fall through

    logger.warning("⚠️  Could not parse JSON from LLM. Returning raw text.")
    logger.debug(f"Raw LLM response was:\n{raw_text[:1000]}")
    return {
        "document_type": "parse_error",
        "raw_text": raw_text[:4000],
        "error": "Failed to parse structured JSON from LLM response",
    }

# ─── Save JSON Output ─────────────────────────────────────────────────────────

def save_json_output(data: dict, output_dir: str, source_filename: str) -> str:
    """Save extracted JSON to the output folder."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = Path(source_filename).stem
    safe_stem = re.sub(r"[^\w\-]", "_", stem)
    output_filename = f"{safe_stem}_{timestamp}.json"
    output_path = os.path.join(output_dir, output_filename)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    logger.info(f"💾 JSON saved: {output_path}")
    return output_path


# ─── Main Extraction Pipeline ─────────────────────────────────────────────────

def extract_document(
    file_path: str,
    output_dir: str = "./output_json",
    model: str = "qwen2.5:3b",        # FIX 2: was qwen3.5:2b — not a valid tag
    doc_type_override: Optional[str] = None,
) -> dict:
    file_path = str(Path(file_path).resolve())
    ext = Path(file_path).suffix.lower()
    job_id = str(uuid.uuid4())[:8]

    logger.info(f"🚀 Starting extraction job [{job_id}]: {Path(file_path).name}")

    # Step 1: Extract raw text (one branch only, result is reused throughout)
    if ext == ".pdf":
        raw_text = extract_text_from_pdf(file_path)
    elif ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"]:
        raw_text = extract_text_with_easyocr(file_path)
    else:
        raise ValueError(
            f"Unsupported file type: {ext}. Supported: PDF, JPG, PNG, BMP, TIFF, WEBP"
        )

    if not raw_text.strip():
        logger.warning("⚠️  No text extracted from document!")
        raw_text = "[No readable text found in document]"

    # Step 2: Detect document type
    doc_type = doc_type_override or detect_document_type(raw_text)

    # Step 3: Select prompt and reinforce JSON-only instruction
    base_prompt = EXTRACTION_PROMPTS.get(doc_type, EXTRACTION_PROMPTS["general_document"])

    prompt = f"""{base_prompt}
    
STRICT OUTPUT RULES — violating any of these will break the pipeline:
- Output ONLY the raw JSON object
- Do NOT include any explanation, commentary, or preamble
- Do NOT wrap in markdown fences (no ```)
- Do NOT include <think> or reasoning blocks
- Use empty string "" for any field not found in the document
- All numeric fields must be a number (0.0 if unknown), not a string
"""

    # Step 4: Call Ollama
    llm_response = call_ollama(prompt, text=raw_text, model=model)

    # Step 5: Parse JSON (now with think-block stripping + non-greedy regex)
    extracted_data = parse_json_from_llm(llm_response)

    extracted_data["_raw_ocr_text"] = raw_text

    # Step 6: Enrich with processing metadata
    extracted_data["_extraction_metadata"] = {
        "job_id": job_id,
        "source_file": Path(file_path).name,
        "source_path": file_path,
        "processed_at": datetime.now().isoformat(),
        "detected_doc_type": doc_type,
        "ocr_engine": "EasyOCR",
        "llm_model": model,
        "raw_text_length": len(raw_text),
    }

    # Step 7: Save JSON
    json_path = save_json_output(extracted_data, output_dir, Path(file_path).name)
    extracted_data["_extraction_metadata"]["output_json_path"] = json_path

    logger.info(f"✅ Extraction complete [{job_id}]: {json_path}")
    return extracted_data


# ─── CLI Usage ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Intelligent Document Extractor - PaddleOCR + Ollama"
    )
    parser.add_argument("file", help="Path to input document (PDF/image)")
    parser.add_argument("--output", "-o", default="./output_json", help="Output JSON folder")
    parser.add_argument("--model", "-m", default="qwen3.5:2b", help="Ollama model name")
    parser.add_argument(
        "--type", "-t",
        choices=["receipt", "invoice", "prescription", "diagnostic_report", "general_document"],
        help="Override document type detection"
    )
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        result = extract_document(
            file_path=args.file,
            output_dir=args.output,
            model=args.model,
            doc_type_override=args.type
        )
        print("\n" + "="*60)
        print(f"✅ Extraction successful!")
        print(f"📁 Output: {result['_extraction_metadata']['output_json_path']}")
        print("="*60)
        print(json.dumps(result, indent=2))

    except Exception as e:
        logger.error(f"❌ Extraction failed: {e}")
        raise
