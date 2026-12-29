"""Core infrastructure for the Synoptix extraction engine."""

from .errors import (
    CorruptedFileError,
    DocumentNotFoundError,
    EmptyFileError,
    ExportError,
    ExportNotFoundError,
    ExtractionError,
    FileTooLargeError,
    InvalidConfigurationError,
    JobCancelledError,
    JobNotCancellableError,
    JobNotFoundError,
    JobNotReadyError,
    OCRUnavailableError,
    SynoptixError,
    UnsupportedExportFormatError,
    UnsupportedFormatError,
)

__all__ = [
    "CorruptedFileError",
    "DocumentNotFoundError",
    "EmptyFileError",
    "ExportError",
    "ExportNotFoundError",
    "ExtractionError",
    "FileTooLargeError",
    "InvalidConfigurationError",
    "JobCancelledError",
    "JobNotCancellableError",
    "JobNotFoundError",
    "JobNotReadyError",
    "OCRUnavailableError",
    "SynoptixError",
    "UnsupportedExportFormatError",
    "UnsupportedFormatError",
]
