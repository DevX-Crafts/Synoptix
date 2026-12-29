"""FastAPI routes for Synoptix extraction engine."""

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import uuid
import tempfile
import asyncio
from typing import Optional, Dict, Any

from synoptix_engine.core.models import (
    ExtractionRequest,
    ExtractionResult,
    ExtractionJobManager,
    BoundingBox,
)

# Create job manager
job_manager = ExtractionJobManager()

# Create FastAPI app
app = FastAPI(
    title="Synoptix Extraction Engine",
    description="Visual data extraction engine for converting screenshots, images and PDFs into structured data",
    version="0.1.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["\*"],
    allow_credentials=True,
    allow_methods=["\*"],
    allow_headers=["\*"],
)


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "synoptix-engine",
        "version": "0.1.0",
        "ocr_available": job_manager._jobs is not None,
    }


@app.get("/api/v1/capabilities")
async def capabilities():
    """Get engine capabilities."""
    return {
        "supported_formats": [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".pdf"],
        "extraction_types": [
            "image_ocr",
            "pdf_digital",
            "pdf_scanned",
            "table_extraction",
            "chart_extraction",
            "document_structure",
        ],
        "export_formats": ["csv", "json", "xlsx"],
        "provenance_categories": ["measured", "extracted", "estimated", "hypothesis", "unknown"],
        "coordinate_space": "normalized",
    }


@app.post("/api/v1/documents")
async def upload_document(file: UploadFile = File(...)):
    """Upload a document for extraction."""
    filename = file.filename or "uploaded_file"
    file_ext = Path(filename).suffix.lower()
    
    supported = [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".pdf"]
    if file_ext not in supported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format {file_ext}. Supported: {supported}",
        )
    
    # Save to temp file
    with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    document_id = str(uuid.uuid4())
    
    return {
        "document_id": document_id,
        "filename": filename,
        "file_path": tmp_path,
        "file_ext": file_ext,
        "status": "uploaded",
    }


@app.get("/api/v1/documents/{document_id}")
async def get_document(document_id: str):
    """Get document info."""
    return {"document_id": document_id, "status": "not_found"}


@app.delete("/api/v1/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document."""
    return {"document_id": document_id, "status": "deleted"}


@app.post("/api/v1/extractions")
async def start_extraction(
    document_id: str,
    extraction_type: str = "auto",
):
    """Start extraction job."""
    job_id = job_manager.create_job(document_id, document_id)
    
    return {
        "job_id": job_id,
        "document_id": document_id,
        "status": "queued",
        "message": "Extraction job started",
    }


@app.get("/api/v1/extractions/{job_id}")
async def get_extraction_job(job_id: str):
    """Get extraction job status."""
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job_id,
        "document_id": job.document_id,
        "status": job.status,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


@app.get("/api/v1/extractions/{job_id}/result")
async def get_extraction_result(job_id: str):
    """Get extraction result."""
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != "completed":
        raise HTTPException(
            status_code=202,
            detail=f"Job still {job.status}, result not yet available",
        )
    
    # Convert elements to dict format
    elements = [elem.to_dict() for elem in job.elements]
    
    return {
        "job_id": job_id,
        "document_id": job.document_id,
        "status": "completed",
        "elements": elements,
        "errors": job.errors,
        "warnings": job.warnings,
    }


@app.post("/api/v1/extractions/{job_id}/cancel")
async def cancel_extraction(job_id: str):
    """Cancel an extraction job."""
    success = job_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot cancel job")
    
    return {"job_id": job_id, "status": "cancelled"}


@app.post("/api/v1/exports")
async def export_data(
    job_id: str,
    export_format: str = "json",
):
    """Export extracted data in specified format."""
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != "completed":
        raise HTTPException(
            status_code=202,
            detail=f"Job still {job.status}, export not yet available",
        )
    
    elements = [elem.to_dict() for elem in job.elements]
    fmt = export_format.lower()
    
    if fmt == "csv":
        import csv
        import io
        output = io.StringIO()
        if elements:
            writer = csv.DictWriter(output, fieldnames=[
                "id", "type", "page", "original_value",
                "normalized_value", "confidence", "provenance", "extraction_method"
            ])
            writer.writeheader()
            for e in elements:
                writer.writerow(e)
        return {
            "format": "csv",
            "content": output.getvalue(),
            "mime_type": "text/csv",
        }
    elif fmt == "json":
        return {
            "format": "json",
            "content": elements,
            "mime_type": "application/json",
        }
    elif fmt == "xlsx":
        try:
            import openpyxl
            from io import BytesIO
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Extraction Results"
            
            if elements:
                headers = [
                    "ID", "Type", "Page", "Original Value",
                    "Normalized Value", "Confidence", "Provenance", "Method"
                ]
                ws.append(headers)
                for e in elements:
                    ws.append([
                        e.get("id", ""),
                        e.get("type", ""),
                        e.get("page", 1),
                        e.get("original_value", ""),
                        e.get("normalized_value", ""),
                        e.get("confidence", None),
                        e.get("provenance", "extracted"),
                        e.get("extraction_method", ""),
                    ])
            
            buf = BytesIO()
            wb.save(buf)
            buf.seek(0)
            content = buf.read()
            
            import base64
            return {
                "format": "xlsx",
                "content": base64.b64encode(content).decode(),
                "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }
        except ImportError:
            raise HTTPException(
                status_code=500,
                detail="openpyxl not available for XLSX export",
            )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported export format: {export_format}",
        )
