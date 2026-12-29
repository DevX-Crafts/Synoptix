"""Local-first FastAPI service for the Synoptix extraction engine."""

from __future__ import annotations

import logging
import os
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from synoptix_engine import ENGINE_VERSION
from synoptix_engine.config import Settings
from synoptix_engine.core.errors import (
    ExportNotFoundError,
    JobCancelledError,
    JobNotCancellableError,
    JobNotFoundError,
    JobNotReadyError,
    SynoptixError,
)
from synoptix_engine.core.extraction import ExtractionPipeline
from synoptix_engine.core.models import ExtractionJobManager, JobRecord
from synoptix_engine.core.storage import LocalStore, SUPPORTED_MIME_TYPES
from synoptix_engine.exporters import build_export
from synoptix_engine.ocr.tesseract import get_default_ocr_engine
from synoptix_engine.schemas.api import (
    CancelResponse,
    CapabilitiesResponse,
    CreateExtractionRequest,
    DocumentResponse,
    ErrorResponse,
    ExportRequest,
    ExportResponse,
    ExtractionJobResponse,
    HealthResponse,
)
from synoptix_engine.schemas.result import ExtractionResult
from synoptix_engine.schemas.common import PROVENANCE_VALUES

logger = logging.getLogger("synoptix.engine")


class EngineRuntime:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or Settings.from_env()
        self.settings.ensure_dirs()
        self.started_at = time.monotonic()
        self.pipeline = ExtractionPipeline(self.settings)
        self.store = LocalStore(self.settings)
        self.jobs = ExtractionJobManager()
        self.executor = ThreadPoolExecutor(
            max_workers=self.settings.max_workers,
            thread_name_prefix="synoptix-extraction",
        )
        self._events: dict[str, threading.Event] = {}
        self._futures: dict[str, Future] = {}
        self._lock = threading.RLock()

    def submit(self, request: CreateExtractionRequest, document: DocumentResponse) -> JobRecord:
        job_id = self.jobs.create_job(str(uuid4()), request.document_id)
        event = threading.Event()
        path = self.store.document_path(request.document_id)
        self.jobs.update_job(
            job_id,
            "queued",
            progress=0,
            stage="queued",
            message="Extraction queued",
            warnings=list(document.warnings),
            job_metrics={"effective_config": request.model_dump(mode="json")},
        )
        with self._lock:
            self._events[job_id] = event
            try:
                future = self.executor.submit(self._run_job, job_id, path, request, event)
            except Exception:
                self._events.pop(job_id, None)
                self.jobs.update_job(
                    job_id,
                    "failed",
                    error="The extraction worker could not be started.",
                    errors=["The extraction worker could not be started."],
                )
                raise
            self._futures[job_id] = future
        record = self.jobs.get_job(job_id)
        if record is None:
            raise RuntimeError("The newly created extraction job disappeared.")
        return record

    def _run_job(
        self,
        job_id: str,
        path: Path,
        request: CreateExtractionRequest,
        cancel_event: threading.Event,
    ) -> None:
        job = self.jobs.get_job(job_id)
        if job is None or cancel_event.is_set():
            return
        self.jobs.update_job(job_id, "processing", progress=0, stage="starting", message="Starting extraction")

        def report(progress: float, message: str) -> None:
            self.jobs.update_job(
                job_id,
                "processing",
                progress=round(max(0, min(progress, 100)), 1),
                stage=message,
                message=message,
            )

        try:
            result = self.pipeline.extract(
                path,
                document_id=request.document_id,
                job_id=job_id,
                config=request.model_dump(mode="json"),
                progress=report,
                cancel_event=cancel_event,
            )
            if cancel_event.is_set():
                raise JobCancelledError()
            self.jobs.update_job(
                job_id,
                "completed",
                progress=100,
                stage="completed",
                message="Extraction complete",
                warnings=result.warnings,
                result=result,
                job_metrics={
                    **(self.jobs.get_job(job_id).job_metrics or {}),
                    "duration_ms": result.duration_ms,
                },
            )
        except JobCancelledError:
            self.jobs.update_job(job_id, "cancelled", stage="cancelled", message="Extraction cancelled")
        except SynoptixError as exc:
            logger.warning("Extraction job %s failed: %s", job_id, exc.message)
            self.jobs.update_job(
                job_id,
                "failed",
                stage="failed",
                message=exc.message,
                error=exc.message,
                errors=[exc.message],
            )
        except Exception:
            logger.exception("Unexpected extraction failure for job %s", job_id)
            self.jobs.update_job(
                job_id,
                "failed",
                stage="failed",
                message="The extraction engine encountered an unexpected error.",
                error="The extraction engine encountered an unexpected error.",
                errors=["The extraction engine encountered an unexpected error."],
            )
        finally:
            with self._lock:
                self._events.pop(job_id, None)
                self._futures.pop(job_id, None)

    def cancel(self, job_id: str) -> JobRecord:
        job = self.jobs.get_job(job_id)
        if job is None:
            raise JobNotFoundError()
        with self._lock:
            event = self._events.get(job_id)
            future = self._futures.get(job_id)
        if job.status in {"completed", "failed", "cancelled"} or event is None:
            raise JobNotCancellableError()
        event.set()
        if future is not None:
            if future.cancel():
                with self._lock:
                    self._events.pop(job_id, None)
                    self._futures.pop(job_id, None)
        if not self.jobs.cancel_job(job_id):
            raise JobNotCancellableError()
        updated = self.jobs.get_job(job_id)
        if updated is None:
            raise JobNotFoundError()
        return updated

    def close(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)


def _job_response(job: JobRecord, filename: Optional[str] = None) -> ExtractionJobResponse:
    effective = (job.job_metrics or {}).get("effective_config")
    config = None
    if isinstance(effective, dict):
        options = effective.get("options", {})
        config = {
            "extraction_type": effective.get("extraction_type", "auto"),
            "pages": options.get("pages") or [],
            "total_pages": len(options.get("pages") or []),
            "extract_text": options.get("extract_text") is not False,
            "extract_tables": options.get("extract_tables") is not False,
            "extract_charts": options.get("extract_charts") is not False,
            "extract_structure": options.get("extract_structure") is True,
            "languages": options.get("languages") or [],
            "pdf_dpi": 200,
            "preprocessing": options.get("preprocessing") or {},
            "advanced": options.get("advanced") or {},
        }
    return ExtractionJobResponse(
        job_id=job.job_id,
        id=job.job_id,
        document_id=job.document_id,
        document_filename=filename,
        status=job.status,
        progress=job.progress,
        stage=job.stage,
        message=job.message,
        error=job.error,
        errors=job.errors,
        warnings=job.warnings,
        created_at=job.created_at.isoformat(),
        updated_at=job.updated_at.isoformat(),
        started_at=job.started_at.isoformat() if job.started_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        duration_ms=(job.job_metrics or {}).get("duration_ms"),
        config=config,
    )


def _request_error(error: SynoptixError) -> HTTPException:
    return HTTPException(status_code=error.http_status, detail=error.to_payload())


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    runtime = EngineRuntime(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        runtime.close()

    app = FastAPI(
        title="Synoptix Extraction Engine",
        description="Local visual document extraction API.",
        version=ENGINE_VERSION,
        lifespan=lifespan,
    )
    app.state.runtime = runtime
    app.add_exception_handler(SynoptixError, lambda _request, exc: JSONResponse(
        status_code=exc.http_status, content=exc.to_payload()
    ))
    app.add_exception_handler(ValidationError, lambda _request, exc: JSONResponse(
        status_code=422,
        content={"detail": exc.errors(include_input=False)},
    ))

    if runtime.settings.enable_cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://tauri.localhost",
                "https://tauri.localhost",
                "tauri://localhost",
            ],
            allow_credentials=False,
            allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
            allow_headers=["Accept", "Content-Type"],
        )

    @app.get("/api/v1/health", response_model=HealthResponse)
    async def health_check() -> HealthResponse:
        availability = runtime.pipeline.ocr.availability()
        writable = runtime.settings.data_dir.exists() and runtime.settings.data_dir.is_dir()
        return HealthResponse(
            status="healthy",
            version=ENGINE_VERSION,
            uptime_seconds=round(time.monotonic() - runtime.started_at, 3),
            ocr_available=availability.available,
            ocr_engine=availability.engine,
            ocr_languages=availability.languages,
            data_dir_writable=writable and os.access(runtime.settings.data_dir, os.W_OK),
        )

    @app.get("/api/v1/capabilities", response_model=CapabilitiesResponse)
    async def capabilities() -> CapabilitiesResponse:
        availability = runtime.pipeline.availability()
        return CapabilitiesResponse(
            version=ENGINE_VERSION,
            supported_formats=sorted(SUPPORTED_MIME_TYPES),
            export_formats=["json", "csv", "xlsx"],
            extraction_types=["auto", "full", "text", "table", "chart"],
            ocr_available=availability.available,
            ocr_languages=availability.languages,
            default_ocr_languages=list(runtime.settings.ocr_default_languages),
            max_file_size_bytes=runtime.settings.max_upload_bytes,
            max_upload_mb=round(runtime.settings.max_upload_bytes / 1024 / 1024, 2),
            max_image_pixels=runtime.settings.max_image_pixels,
            max_pdf_pages=runtime.settings.max_pdf_pages,
            pdf_analysis_dpi=runtime.settings.pdf_dpi,
            provenance_categories=PROVENANCE_VALUES,
            features={
                "image_ocr": availability.available,
                "digital_pdf_text": True,
                "scanned_pdf_ocr": availability.available,
                "image_table_detection": True,
                "pdf_vector_tables": True,
                "chart_value_extraction": False,
            },
            limits={
                "max_workers": runtime.settings.max_workers,
                "ocr_timeout_seconds": runtime.settings.ocr_timeout_seconds,
            },
            notes=(
                ["Install Tesseract OCR and at least one language pack to enable OCR."]
                if not availability.available
                else []
            ),
        )

    @app.post("/api/v1/documents", response_model=DocumentResponse, status_code=201)
    async def upload_document(file: UploadFile = File(...)) -> DocumentResponse:
        try:
            return await runtime.store.save_upload(file, runtime.pipeline)
        except SynoptixError as exc:
            raise _request_error(exc) from exc

    @app.get("/api/v1/documents/{document_id}", response_model=DocumentResponse)
    async def get_document(document_id: str) -> DocumentResponse:
        try:
            return runtime.store.get_document(document_id)
        except SynoptixError as exc:
            raise _request_error(exc) from exc

    @app.delete("/api/v1/documents/{document_id}")
    async def delete_document(document_id: str) -> dict[str, str]:
        active = [
            job
            for job in runtime.jobs.jobs_for_document(document_id)
            if job.document_id == document_id and job.status in {"queued", "processing"}
        ]
        if active:
            raise HTTPException(status_code=409, detail="Cannot delete a document with an active extraction job.")
        try:
            runtime.store.delete_document(document_id)
        except SynoptixError as exc:
            raise _request_error(exc) from exc
        return {"document_id": document_id, "status": "deleted"}

    @app.post("/api/v1/extractions", response_model=ExtractionJobResponse, status_code=202)
    async def start_extraction(
        payload: Optional[CreateExtractionRequest] = None,
        document_id: Optional[str] = Query(default=None),
        extraction_type: str = Query(default="auto"),
        languages: Optional[str] = Query(default=None),
        pages: Optional[str] = Query(default=None),
        extract_text: Optional[bool] = Query(default=None),
        extract_tables: Optional[bool] = Query(default=None),
        extract_charts: Optional[bool] = Query(default=None),
        deskew: Optional[bool] = Query(default=None),
        denoise: Optional[bool] = Query(default=None),
        contrast_enhance: Optional[bool] = Query(default=None),
    ) -> ExtractionJobResponse:
        if payload is None:
            if not document_id:
                raise HTTPException(status_code=422, detail="document_id is required.")
            options: dict[str, Any] = {}
            if languages:
                options["languages"] = [lang.strip() for lang in languages.split(",") if lang.strip()]
            if pages:
                try:
                    options["pages"] = [int(page.strip()) for page in pages.split(",") if page.strip()]
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="pages must be comma-separated integers.") from exc
            for name, value in (
                ("extract_text", extract_text),
                ("extract_tables", extract_tables),
                ("extract_charts", extract_charts),
            ):
                if value is not None:
                    options[name] = value
            preprocessing = {
                key: value
                for key, value in (
                    ("deskew", deskew),
                    ("denoise", denoise),
                    ("contrast_enhance", contrast_enhance),
                )
                if value is not None
            }
            if preprocessing:
                options["preprocessing"] = preprocessing
            try:
                payload = CreateExtractionRequest.model_validate(
                    {"document_id": document_id, "extraction_type": extraction_type, "options": options}
                )
            except ValidationError as exc:
                raise HTTPException(status_code=422, detail=exc.errors(include_input=False)) from exc
        try:
            document = runtime.store.get_document(payload.document_id)
            job = runtime.submit(payload, document)
        except SynoptixError as exc:
            raise _request_error(exc) from exc
        return _job_response(job, document.filename)

    @app.get("/api/v1/extractions/{job_id}", response_model=ExtractionJobResponse)
    async def get_extraction_job(job_id: str) -> ExtractionJobResponse:
        job = runtime.jobs.get_job(job_id)
        if job is None:
            raise _request_error(JobNotFoundError())
        try:
            document = runtime.store.get_document(job.document_id)
            filename = document.filename
        except SynoptixError:
            filename = None
        return _job_response(job, filename)

    @app.get("/api/v1/extractions/{job_id}/result", response_model=ExtractionResult)
    async def get_extraction_result(job_id: str):
        job = runtime.jobs.get_job(job_id)
        if job is None:
            raise _request_error(JobNotFoundError())
        if job.status == "failed":
            raise HTTPException(status_code=409, detail=job.error or "Extraction job failed.")
        if job.status == "cancelled":
            raise HTTPException(status_code=409, detail="Extraction job was cancelled.")
        if job.status != "completed" or job.result is None:
            return JSONResponse(status_code=202, content={"detail": f"Job is {job.status}."})
        return job.result

    @app.post("/api/v1/extractions/{job_id}/cancel", response_model=CancelResponse)
    async def cancel_extraction(job_id: str) -> CancelResponse:
        try:
            job = runtime.cancel(job_id)
        except SynoptixError as exc:
            raise _request_error(exc) from exc
        return CancelResponse(
            job_id=job.job_id,
            document_id=job.document_id,
            status=job.status,
            message="Cancellation requested.",
        )

    @app.post("/api/v1/exports", response_model=ExportResponse)
    async def export_data(
        payload: Optional[ExportRequest] = None,
        job_id: Optional[str] = Query(default=None),
        document_id: Optional[str] = Query(default=None),
        export_format: str = Query(default="json"),
    ) -> ExportResponse:
        if payload is None:
            if not job_id and not document_id:
                raise HTTPException(status_code=422, detail="job_id or document_id is required.")
            payload = ExportRequest(job_id=job_id, document_id=document_id, format=export_format)
        data: Any = payload.data
        if data is None:
            if not payload.job_id:
                raise HTTPException(status_code=422, detail="job_id or corrected result data is required.")
            job = runtime.jobs.get_job(payload.job_id)
            if job is None:
                raise _request_error(JobNotFoundError())
            if job.status != "completed" or job.result is None:
                raise _request_error(JobNotReadyError())
            if payload.document_id and payload.document_id != job.document_id:
                raise HTTPException(status_code=422, detail="job_id does not belong to document_id.")
            data = job.result
        elif payload.job_id:
            job = runtime.jobs.get_job(payload.job_id)
            if job is None:
                raise _request_error(JobNotFoundError())
            if job.status != "completed":
                raise _request_error(JobNotReadyError())
            if payload.document_id and payload.document_id != job.document_id:
                raise HTTPException(status_code=422, detail="job_id does not belong to document_id.")
        response, content = build_export(data, payload.format, include_evidence=payload.include_evidence)
        runtime.store.write_export(response, content)
        return response

    @app.get("/api/v1/exports/{export_id}/download")
    async def download_export(export_id: str) -> FileResponse:
        try:
            path = runtime.store.export_path(export_id)
        except ExportNotFoundError as exc:
            raise _request_error(exc) from exc
        return FileResponse(path, filename=path.name, media_type="application/octet-stream")

    return app


app = create_app()

__all__ = ["app", "create_app"]
