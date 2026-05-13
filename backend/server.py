"""
Intelligent Document Extractor - FastAPI Web Server
Provides REST API for document upload, extraction, and JSON storage management.
"""

import os
import json
import shutil
import uuid
from pathlib import Path
from datetime import datetime
from typing import Counter, Optional, List
import logging

from fastapi import FastAPI, File, UploadFile, HTTPException, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Import our extractor
from backend.extractor import extract_document, detect_document_type

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── Config ───────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.parent
OUTPUT_DIR = BASE_DIR / "output_json"
UPLOAD_DIR = BASE_DIR / "uploads_temp"
STATIC_DIR = BASE_DIR / "frontend"

OUTPUT_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:2b")
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"}

# ─── App Setup ────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Intelligent Document Extractor API",
    description="Extract structured JSON from receipts, invoices, prescriptions & diagnostic reports",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job tracker
jobs: dict = {}


# ─── Models ───────────────────────────────────────────────────────────────────

class JobStatus(BaseModel):
    job_id: str
    status: str  # pending | processing | complete | failed
    filename: str
    doc_type: Optional[str] = None
    output_path: Optional[str] = None
    result: Optional[dict] = None
    error: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


# ─── Background Extraction Task ───────────────────────────────────────────────

def run_extraction_job(job_id: str, file_path: str, doc_type_override: Optional[str]):
    """Background task: runs extraction and updates job tracker."""
    jobs[job_id]["status"] = "processing"

    try:
        result = extract_document(
            file_path=file_path,
            output_dir=str(OUTPUT_DIR),
            model=OLLAMA_MODEL,
            doc_type_override=doc_type_override
        )
        jobs[job_id].update({
            "status": "complete",
            "doc_type": result.get("document_type") or result.get("_extraction_metadata", {}).get("detected_doc_type"),
            "output_path": result["_extraction_metadata"]["output_json_path"],
            "result": result,
            "completed_at": datetime.now().isoformat()
        })
        logger.info(f"✅ Job {job_id} complete")
    except Exception as e:
        jobs[job_id].update({
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.now().isoformat()
        })
        logger.error(f"❌ Job {job_id} failed: {e}")
    finally:
        # Clean up temp file
        try:
            os.remove(file_path)
        except Exception:
            pass


# ─── API Routes ───────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"message": "Intelligent Document Extractor API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """Check Ollama connectivity."""
    import requests as req
    ollama_ok = False
    try:
        r = req.get("http://localhost:11434/api/tags", timeout=3)
        ollama_ok = r.status_code == 200
        models = [m["name"] for m in r.json().get("models", [])]
    except Exception:
        models = []

    return {
        "status": "ok",
        "ollama_connected": ollama_ok,
        "ollama_model": OLLAMA_MODEL,
        "available_models": models,
        "output_dir": str(OUTPUT_DIR),
        "total_extractions": len(list(OUTPUT_DIR.glob("*.json")))
    }


@app.post("/extract", response_model=dict)
async def extract_document_endpoint(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    doc_type: Optional[str] = Form(None),
    async_mode: bool = Form(False)
):
    """
    Upload a document for extraction.
    - file: PDF or image file
    - doc_type: optional override (receipt/invoice/prescription/diagnostic_report)
    - async_mode: if True, returns job_id immediately; if False, waits for result
    """
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Save uploaded file temporarily
    job_id = str(uuid.uuid4())[:12]
    temp_path = UPLOAD_DIR / f"{job_id}{ext}"

    with open(temp_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    jobs[job_id] = {
        "job_id": job_id,
        "status": "pending",
        "filename": file.filename,
        "doc_type": doc_type,
        "output_path": None,
        "result": None,
        "error": None,
        "created_at": datetime.now().isoformat(),
        "completed_at": None
    }

    if async_mode:
        background_tasks.add_task(run_extraction_job, job_id, str(temp_path), doc_type)
        return {"job_id": job_id, "status": "pending", "message": "Extraction started asynchronously"}
    else:
        # Synchronous extraction
        run_extraction_job(job_id, str(temp_path), doc_type)
        job = jobs[job_id]
        if job["status"] == "failed":
            raise HTTPException(status_code=500, detail=job["error"])
        return job


@app.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Poll extraction job status."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return jobs[job_id]


@app.get("/jobs")
async def list_jobs(limit: int = 20):
    """List recent extraction jobs."""
    sorted_jobs = sorted(
        jobs.values(),
        key=lambda j: j["created_at"],
        reverse=True
    )
    return {"jobs": sorted_jobs[:limit], "total": len(jobs)}


@app.get("/results")
async def list_results():
    """List all saved JSON extraction results."""
    results = []
    for json_file in sorted(OUTPUT_DIR.glob("*.json"), reverse=True):
        try:
            with open(json_file) as f:
                data = json.load(f)
            meta = data.get("_extraction_metadata", {})
            results.append({
                "filename": json_file.name,
                "path": str(json_file),
                "size_bytes": json_file.stat().st_size,
                "modified": datetime.fromtimestamp(json_file.stat().st_mtime).isoformat(),
                "document_type": data.get("detected_doc_type", "unknown"),
                "source_file": meta.get("source_file", ""),
                "processed_at": meta.get("processed_at", ""),
                "job_id": meta.get("job_id", "")
            })
        except Exception:
            pass
    return {"results": results, "total": len(results)}


@app.get("/results/{filename}")
async def get_result(filename: str):
    """Fetch a specific extraction result JSON."""
    json_path = OUTPUT_DIR / filename
    if not json_path.exists():
        raise HTTPException(status_code=404, detail=f"Result file '{filename}' not found")
    with open(json_path) as f:
        return json.load(f)


@app.delete("/results/{filename}")
async def delete_result(filename: str):
    """Delete a specific extraction result."""
    json_path = OUTPUT_DIR / filename
    if not json_path.exists():
        raise HTTPException(status_code=404, detail=f"Result file '{filename}' not found")
    json_path.unlink()
    return {"message": f"Deleted {filename}"}


@app.get("/stats")
async def get_stats():
    """Get extraction statistics."""
    results = list(OUTPUT_DIR.glob("*.json"))
    doc_types = {}
    for json_file in results:
        try:
            with open(json_file) as f:
                data = json.load(f)
            # dt = data.get("detected_doc_type", "unknown")
            dt = data.get("document_type") or data.get("_extraction_metadata", {}).get("detected_doc_type", "unknown")
            doc_types[dt] = doc_types.get(dt, 0) + 1
        except Exception:
            pass

    return {
        "total_extractions": len(results),
        "by_document_type": doc_types,
        "jobs_in_memory": len(jobs),
        "jobs_by_status": {
            "pending": sum(1 for j in jobs.values() if j["status"] == "pending"),
            "processing": sum(1 for j in jobs.values() if j["status"] == "processing"),
            "complete": sum(1 for j in jobs.values() if j["status"] == "complete"),
            "failed": sum(1 for j in jobs.values() if j["status"] == "failed"),
        }
    }


# Mount static frontend
if STATIC_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(STATIC_DIR), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
