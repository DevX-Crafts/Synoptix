"""API endpoints for Synoptix extraction engine."""

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pathlib import Path

# Initialize app
app = FastAPI(
    title="Synoptix Extraction Engine",
    description="Visual data extraction engine for converting screenshots, images and PDFs into structured data",
    version="0.1.0",
)

# Job manager
job_manager = None

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "synoptix-engine"}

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
    }

@app.post("/api/v1/documents")
async def upload_document(
    file: UploadFile = File(...),
    extraction_config: Optional[dict] = None,
):
    """Upload a document for extraction."""
    import uuid
    import tempfile

    # Validate file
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
    # In a real implementation, this would look up the document
    return {"document_id": document_id, "status": "not_found", "detail": "Use /extractions to start extraction"}

@app.delete("/api/v1/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document."""
    return {"document_id": document_id, "status": "deleted"}

@app.post("/api/v1/extractions")
async def start_extraction(
    document_id: str,
    extraction_type: str = "auto",
    background_tasks: BackgroundTasks,
):
    """Start extraction job."""
    import uuid

    job_id = str(uuid.uuid4())

    # Create job in manager
    result = job_manager.create_job() if job_manager else type('obj', (object,), {'create_job': lambda self: str(uuid.uuid4())})()

    # Schedule background extraction
    background_tasks.add_task(
        process_extraction_background,
        job_id=document_id,  # Using document_id as job identifier for now
        extraction_type=extraction_type,
    )

    return {
        "job_id": job_id,
        "document_id": document_id,
        "status": "queued",
        "message": "Extraction job started",
    }

async def process_extraction_background(
    job_id: str,
    extraction_type: str,
):
    """Background extraction processing."""
    pass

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
    return {
        "job_id": job_id,
        "document_id": job.document_id,
        "status": "completed",
        "elements": [
            {
                "id": e.id,
                "type": e.element_type,
                "page": e.page_number,
                "bbox": {
                    "x": e.bounding_box.x,
                    "y": e.bounding_box.y,
                    "width": e.bounding_box.width,
                    "height": e.bounding_box.height,
                },
                "original_value": e.original_value,
                "normalized_value": e.normalized_value,
                "confidence": e.confidence,
                "provenance": e.provenance,
                "method": e.extraction_method,
            }
            for e in job.elements
        ],
        "errors": job.errors,
        "warnings": job.warnings,
    }

@app.post("/api/v1/extractions/{job_id}/cancel")
async def cancel_extraction(job_id: str):
    """Cancel an extraction job."""
    success = job_manager.cancel_job(job_id) if job_manager else False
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

    format_lower = export_format.lower()
    elements = [e.__dict__ for e in job.elements]

    if format_lower == "csv":
        import csv
        import io
        output = io.StringIO()
        if elements:
            writer = csv.DictWriter(output, fieldnames=[
                "id", "type", "page", "original_value", "normalized_value",
                "confidence", "provenance", "extraction_method"
            ])
            writer.writeheader()
            for e in elements:
                writer.writerow(e)
        return {"format": "csv", "content": output.getvalue(), "mime_type": "text/csv"}
    elif format_lower == "json":
        return {"format": "json", "content": elements, "mime_type": "application/json"}
    elif format_lower == "xlsx":
        try:
            import openpyxl
            from openpyxl.utils import get_column_letter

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

            import base64
            from io import BytesIO
            buf = BytesIO()
            wb.save(buf)
            buf.seek(0)
            content = buf.read()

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