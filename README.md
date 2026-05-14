<div align="center">

# ⚡ Intelligent Document Extractor

**An AI-powered document intelligence system that extracts structured information from receipts, invoices, prescriptions, diagnostic reports, and general documents using EasyOCR and Ollama.**

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![EasyOCR](https://img.shields.io/badge/OCR-EasyOCR-blue?style=flat-square)](https://github.com/JaidedAI/EasyOCR)
[![Ollama](https://img.shields.io/badge/LLM-Ollama%20%7C%20qwen3.5%3A2b-black?style=flat-square)](https://ollama.com)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)
[![100% Local](https://img.shields.io/badge/Privacy-100%25%20Local-brightgreen?style=flat-square)](#privacy)

> Transform receipts, invoices, prescriptions, and diagnostic reports into validated, schema-driven JSON — using **EasyOCR** for text extraction and **Ollama (qwen3.5:2b)** for intelligent structuring. No cloud APIs. No data leaves your machine.

</div>

---

## 📑 Table of Contents

- [Why This Project Exists](#-why-this-project-exists)
- [What It Does](#-what-it-does)
- [System Architecture](#-system-architecture)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Installation](#-installation)
- [Running the Application](#-running-the-application)
- [The Extraction Pipeline — Deep Dive](#-the-extraction-pipeline--deep-dive)
- [OCR Engine: EasyOCR](#-ocr-engine-easyocr)
- [LLM Engine: Ollama + qwen3.5:2b](#-llm-engine-ollama--qwen352b)
- [PDF Handling](#-pdf-handling)
- [Known Limitations](#-known-limitations)
- [License](#-license)

---

## 💡 Why This Project Exists

Every hospital, clinic, pharmacy, accounting firm, and logistics company drowns in paper. Digitising those documents manually is:

- **Slow** — data entry clerks process ~40 documents/hour
- **Error-prone** — manual transcription has a ~1% error rate (devastating in healthcare)
- **Expensive** — cloud OCR APIs charge per page and send your sensitive data to third-party servers
- **Privacy-risky** — medical records, financial data, and patient PII must not leave controlled environments

**Intelligent Document Extractor** solves this by running the entire AI pipeline on your own hardware — OCR + LLM + storage — producing machine-readable, schema-validated JSON that plugs directly into ERP systems, EHR platforms, and data warehouses.

---

## 🎯 What It Does

## Process Flow
![Extraction Process Flow](./assets/processflow.png)

**Input formats supported:** `PDF`, `JPG`, `JPEG`, `PNG`, `BMP`, `TIFF`, `WEBP`

**Output:** A richly structured JSON file saved to `output_json/` with every field from the document mapped to a typed schema — plus extraction metadata (job ID, model used, OCR engine, processing timestamp).

---

## 🏗 System Architecture

![System Architecture Diagram](./assets/architecture.png)

The system is intentionally **stateless at the extraction layer** — each document goes through an independent pipeline. The API layer holds an in-memory job tracker for async polling, but all persistent state lives in flat JSON files on disk.


---

## 🛠 Tech Stack

| Component | Technology | Purpose |
|---|---|---|
| **OCR Engine** | [EasyOCR 2.0+] | Extracts raw text from images and PDFs. Handles skew, noise, mixed fonts. |
| **LLM** | [Ollama](https://ollama.com) + [qwen3.5:2b](https://ollama.com/library/qwen3.5) | Maps raw OCR text to typed JSON schema using instruction-tuned language model. |
| **PDF → Image** | [pdf2image](https://github.com/Belval/pdf2image) + [Poppler](https://poppler.freedesktop.org/) | Renders each PDF page at 200 DPI before passing to PaddleOCR. |
| **API Server** | [FastAPI](https://fastapi.tiangolo.com/) + [Uvicorn](https://www.uvicorn.org/) | Async REST API with background job queue, multipart file upload. |
| **Frontend** | Vanilla HTML/CSS/JS | Zero-dependency UI — drag & drop, syntax-highlighted JSON viewer, history. |
| **Runtime** | Python 3.11+ | Core language for the entire pipeline. |
| **Storage** | Local filesystem (`output_json/`) | Flat JSON files — no database dependency. |

---

## 📁 Project Structure

```
intelligent-doc-extractor/
│
├── backend/
│   ├── extractor.py          # 🧠 Core extraction pipeline
│   │                         #    - EasyOCR integration
│   │                         #    - PDF → image conversion
│   │                         #    - Document type detection
│   │                         #    - Ollama LLM call with think-mode handling
│   │                         #    - JSON parser with truncation repair
│   │                         #    - JSON enrichment & save
│   │
│   └── server.py             # 🌐 FastAPI web server
│                             #    - POST /extract  (sync + async modes)
│                             #    - GET  /results  (list saved JSONs)
│                             #    - GET  /health   (Ollama connectivity)
│                             #    - GET  /stats    (extraction counts)
│                             #    - DELETE /results/{filename}
│
├── frontend/
│   └── index.html            # 🖥  Single-file web UI
│                             #    - Drag & drop upload
│                             #    - Document type override
│                             #    - Real-time progress feedback
│                             #    - Syntax-highlighted JSON viewer
│                             #    - Extraction history panel
│                             #    - Copy / Download JSON
│
├── output_json/              # 💾 All extracted JSONs saved here
│   └── *.json                #    Filename: {source}_{YYYYMMDD_HHMMSS}.json
│
├── uploads_temp/             # ⏳ Temporary upload staging (auto-cleaned)
│
├── requirements.txt          # 📦 Python dependencies
└── README.md                 # 📖 This file
```

---

## ✅ Prerequisites

Before installing, ensure you have the following on your system.

### 1. Python 3.11 or higher

```bash
python3 --version   # must be 3.11+
```

### 2. Ollama — running locally

Ollama is a local LLM runtime. Install it and pull the model:

```bash
# Install Ollama (Linux)
curl -fsSL https://ollama.com/install.sh | sh

# macOS
brew install ollama

# Start the Ollama daemon
ollama serve

# Pull the model used by this project
ollama pull qwen3.5:2b

# Verify
ollama list
# Should show:  qwen3.5:2b   ...
```

> **Why qwen3.5:2b?** It is small enough (~2GB RAM) to run on any laptop CPU, but its instruction-following capability is strong enough for schema-constrained JSON extraction. Larger models (e.g. `qwen2.5:7b`) produce better results on handwritten or noisy documents.

### 3. Poppler (for PDF support)

`pdf2image` requires Poppler's `pdftoppm` binary.

```bash
# Ubuntu / Debian
sudo apt-get install -y poppler-utils

# macOS
brew install poppler

# Windows
# Download from: https://github.com/oschwartz10612/poppler-windows/releases
# Add the bin/ folder to your PATH
```

---

## 📦 Installation

```bash
# 1. Clone the repository
git clone https://github.com/himmu-01/intelligent-doc-extractor.git
cd intelligent-doc-extractor

# 2. Create and activate a virtual environment (strongly recommended)
python3 -m venv venv
source venv/bin/activate        # Linux / macOS
# venv\Scripts\activate         # Windows

# 3. Install Python dependencies
pip install -r requirements.txt

# On some systems PaddlePaddle needs a specific index
pip install paddlepaddle -i https://pypi.tuna.tsinghua.edu.cn/simple
pip install paddleocr

# 4. Create required directories
mkdir -p output_json uploads_temp
```

---

## 🚀 Running the Application

### Option A — Web UI (Recommended)

**Terminal 1:** Start Ollama (if not already running as a service)
```bash
ollama serve
```

**Terminal 2:** Start the FastAPI server
```bash
cd backend
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

**Browser:** Open `frontend/index.html` directly in your browser  
*(or serve it: `python3 -m http.server 3000 --directory frontend`)*

You will see the full UI at `http://localhost:3000`.

---

### Option B — Python CLI (Scripting / Batch)

```bash
# Basic usage
python3 backend/extractor.py path/to/document.pdf

# Specify output folder
python3 backend/extractor.py receipt.jpg --output ./my_extractions/

# Override document type detection
python3 backend/extractor.py lab_report.pdf --type diagnostic_report

# Use a different Ollama model
python3 backend/extractor.py invoice.png --model qwen2.5:7b

# Verbose logging
python3 backend/extractor.py document.pdf --verbose
```

**Available CLI flags:**

| Flag | Short | Default | Description |
|---|---|---|---|
| `--output` | `-o` | `./output_json` | Directory to save extracted JSON |
| `--model` | `-m` | `qwen3.5:2b` | Ollama model tag |
| `--type` | `-t` | *(auto-detect)* | Force document type: `receipt`, `invoice`, `prescription`, `diagnostic_report` |
| `--verbose` | `-v` | off | Enable DEBUG level logging |

---

### Option C — Direct API Calls (Integration)

```bash
# Health check
curl http://localhost:8000/health

# Extract a document (synchronous — waits for result)
curl -X POST http://localhost:8000/extract \
  -F "file=@/path/to/invoice.pdf" \
  -F "doc_type=invoice"

# Extract asynchronously — get a job_id immediately
curl -X POST http://localhost:8000/extract \
  -F "file=@report.pdf" \
  -F "async_mode=true"

# Poll job status
curl http://localhost:8000/jobs/{job_id}

# List all saved results
curl http://localhost:8000/results

# Fetch a specific result
curl http://localhost:8000/results/invoice_20260513_143022.json

# Delete a result
curl -X DELETE http://localhost:8000/results/invoice_20260513_143022.json

# Get statistics
curl http://localhost:8000/stats
```

---

## 🔬 The Extraction Pipeline — Deep Dive

Understanding each stage helps you debug issues and tune the system.

### Stage 1 — File Input

Supported formats are validated by extension before any processing. PDFs are detected and routed to the PDF handler; all image formats go directly to PaddleOCR.

### Stage 2 — OCR Engine

See [OCR Engine section](#-ocr-engine-paddleocr) below.

### Stage 3 — Document Type Detection

A keyword scoring algorithm counts matches against per-type keyword lists in the OCR text:

```python
DOC_TYPE_KEYWORDS = {
    "receipt":           ["receipt", "cashier", "subtotal", "qty", "change", ...],
    "invoice":           ["invoice", "bill to", "due date", "po number", "vendor", ...],
    "prescription":      ["rx", "prescribed", "sig:", "dispense", "refill", "pharmacy", ...],
    "diagnostic_report": ["laboratory", "test result", "reference range", "pathology", ...],
}
```

The type with the highest keyword match count wins. If all scores are zero, it falls back to `"general_document"`. You can override this with `--type` flag or `doc_type` form field.

### Stage 4 — LLM Call

The appropriate schema prompt is selected and injected. See [LLM Engine section](#-llm-engine-ollama--qwen352b) for prompt design.

### Stage 5 — JSON Parsing

A 4-attempt parsing cascade handles every LLM response pattern.

### Stage 6 — Metadata Enrichment & Save

The parsed dict is enriched with `_raw_ocr_text` and `_extraction_metadata`, then serialised to a timestamped JSON file in `output_json/`.

---

## 🔭 OCR Engine: EasyOCR

![EasyOCR Extraction](./assets/ocr.png)      

**Confidence filtering:** Only lines with a confidence score above **0.5** are included. This filters out blurry, partially visible, or watermarked text that would confuse the LLM.

---

## 🤖 LLM Engine: Ollama + qwen3.5:2b

### Why a local LLM for JSON extraction?

Regex and template matching fail on real-world documents because:
- Field names vary: "Invoice No." vs "Invoice #" vs "Inv Number" vs "Bill No"
- Values span multiple lines
- Handwritten documents have no consistent layout
- A model that has read millions of documents understands context that rules cannot

An instruction-tuned LLM can infer that `"9423380390"` is a phone number and `"30 Years"` is a patient age — even without explicit field labels — because it has learned document semantics.

### Prompt Design

Each document type gets a **schema-first prompt**:

```
You are a [type] data extraction expert. Extract ALL information
from this [type] text into valid JSON.

Return ONLY raw JSON (no markdown, no explanation). Use this schema:
{ ... full typed schema with empty defaults ... }

=== OUTPUT RULES ===
• Output ONLY the raw JSON object
• NO markdown fences, NO ``` backticks
• NO preamble, explanation, or commentary
• NO <think> or reasoning blocks
• Start with { and end with }
• Use "" for missing strings, 0 for missing numbers

DOCUMENT TEXT:
[raw OCR text]

JSON OUTPUT:
```

Providing the full schema as a template:
1. Constrains hallucination — the model fills in fields, not invents new ones
2. Ensures missing fields have typed defaults (`""` or `0`) rather than being omitted
3. Explicitly names all expected output keys so the model doesn't need to infer structure

### Thinking Mode (qwen3.5:2b specific)

Qwen3 models run in **thinking mode by default**, emitting `<think>...</think>` reasoning blocks before their answer. This is useful for complex reasoning but breaks JSON parsing. We disable it at the API level:

```python
"think": False   # Ollama parameter — suppresses <think> blocks for Qwen3
```

The JSON parser also has a fallback that strips think blocks if this flag is not supported by older Ollama versions.

### Context Window Management

For PDFs with long OCR text, the combined prompt + text + expected JSON output can exceed the model's `num_predict` token budget. The system handles this by:

1. **Truncating OCR input** to 3000 characters for PDFs (keeps the most important top-of-document content)
2. **Increasing `num_predict`** to 4096 for adequate JSON output room
3. **JSON repair** for any output that is still truncated

```python
MAX_OCR_CHARS = 3000
num_predict = 4096
timeout = 300   # seconds — PDFs take longer to process
```

---


## 📑 PDF Handling

PDFs are multi-page documents. The pipeline converts each page to a high-resolution PNG before OCR:

![Multipage PDF Handling](./assets/pdfhandling.png)

**DPI = 200** is the sweet spot: high enough for EasyOCR to recognise small fonts (e.g. footer text), low enough to keep processing time under 10 seconds per page on a standard CPU.

Temporary PNG files are created in a `tempfile.TemporaryDirectory()` and automatically deleted after OCR completes — no temp files accumulate on disk.

---

## ⚠️ Known Limitations

| Limitation | Workaround |
|---|---|
| **Handwritten documents** produce lower accuracy OCR | Use a higher-DPI scan (300+); consider a larger LLM model (`qwen2.5:7b`) |
| **Multi-column layouts** (e.g. newspaper-style invoices) confuse PaddleOCR line ordering | Pre-process with a layout analysis tool or manually crop to single columns |
| **Encrypted / password-protected PDFs** cannot be read by `pdf2image` | Decrypt with `qpdf --decrypt input.pdf output.pdf` first |
| **Very long PDFs** (10+ pages) hit the OCR char truncation limit | Increase `MAX_OCR_CHARS` or split the PDF and merge results |
| **Non-English documents** require changing `lang="en"` in PaddleOCR init | Set `lang="ch"` for Chinese, `lang="hi"` for Hindi, etc. |
| **qwen3.5:2b accuracy** drops on extremely noisy or faded scans | Use `qwen2.5:7b` or `llama3.1:8b` for harder documents |
| **Tables with complex merged cells** may be parsed incorrectly | Post-process the JSON and validate numeric fields programmatically |

---

## 🔒 Privacy

This project is **100% local by design.** No data is sent to external servers:

- EasyOCR runs entirely on your CPU/GPU
- Ollama runs entirely on your machine
- All output files stay in `output_json/` on your disk

Medical records, financial documents, and personal information never leave your environment. This makes the system suitable for use in healthcare, legal, and financial settings where data residency requirements apply.

---

## 📜 License

```
MIT License

Copyright (c) 2026 Intelligent Document Extractor Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
```

---

<div align="center">

**::Built for learning::**


</div>
