"""Structured error hierarchy for the Synoptix extraction engine."""

from __future__ import annotations

from typing import Any, Optional


class SynoptixError(Exception):
    """Base class for all errors that are safe to return to API clients."""

    code = "SYNOPTIX_ERROR"
    http_status = 500
    default_message = "The extraction engine could not complete the request."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        code: Optional[str] = None,
        http_status: Optional[int] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        self.message = message or self.default_message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        self.details = details or {}
        super().__init__(self.message)

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "detail": self.message,
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            payload["errors"] = [self.details]
            payload["details"] = self.details
        return payload


class UnsupportedFormatError(SynoptixError):
    code = "UNSUPPORTED_FORMAT"
    http_status = 415
    default_message = "This file format is not supported by Synoptix."


class CorruptedFileError(SynoptixError):
    code = "CORRUPTED_FILE"
    http_status = 400
    default_message = "The uploaded file is corrupted or cannot be decoded."


class EmptyFileError(SynoptixError):
    code = "EMPTY_FILE"
    http_status = 400
    default_message = "The uploaded file is empty."


class FileTooLargeError(SynoptixError):
    code = "FILE_TOO_LARGE"
    http_status = 413
    default_message = "The uploaded file exceeds the configured size limit."


class DocumentNotFoundError(SynoptixError):
    code = "DOCUMENT_NOT_FOUND"
    http_status = 404
    default_message = "The requested document does not exist or was deleted."


class JobNotFoundError(SynoptixError):
    code = "JOB_NOT_FOUND"
    http_status = 404
    default_message = "The requested extraction job does not exist."


class ExportNotFoundError(SynoptixError):
    code = "EXPORT_NOT_FOUND"
    http_status = 404
    default_message = "The requested export does not exist or has expired."


class JobNotReadyError(SynoptixError):
    code = "JOB_NOT_READY"
    http_status = 409
    default_message = "The extraction job has not completed successfully."


class JobNotCancellableError(SynoptixError):
    code = "JOB_NOT_CANCELLABLE"
    http_status = 409
    default_message = "The extraction job is already finished and cannot be cancelled."


class JobCancelledError(SynoptixError):
    code = "JOB_CANCELLED"
    http_status = 409
    default_message = "The extraction job was cancelled."


class InvalidConfigurationError(SynoptixError):
    code = "INVALID_CONFIGURATION"
    http_status = 422
    default_message = "The extraction configuration is invalid."


class OCRUnavailableError(SynoptixError):
    code = "OCR_UNAVAILABLE"
    http_status = 503
    default_message = (
        "OCR is required for this document but no local OCR engine is available. "
        "Install Tesseract OCR and restart the engine."
    )


class ExtractionError(SynoptixError):
    code = "EXTRACTION_FAILED"
    http_status = 500
    default_message = "Extraction failed while processing the document."


class ExportError(SynoptixError):
    code = "EXPORT_FAILED"
    http_status = 500
    default_message = "The export could not be generated."


class UnsupportedExportFormatError(SynoptixError):
    code = "UNSUPPORTED_EXPORT_FORMAT"
    http_status = 422
    default_message = "The requested export format is not supported."
