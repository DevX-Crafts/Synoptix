"""Local document and export storage with bounded upload writes."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import UploadFile

from synoptix_engine.config import Settings
from synoptix_engine.core.errors import (
    CorruptedFileError,
    DocumentNotFoundError,
    EmptyFileError,
    ExportNotFoundError,
    FileTooLargeError,
    UnsupportedFormatError,
)
from synoptix_engine.core.extraction import ExtractionPipeline
from synoptix_engine.schemas.api import DocumentResponse, ExportResponse

SUPPORTED_MIME_TYPES = {
    ".bmp": "image/bmp",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".webp": "image/webp",
}


def _safe_filename(value: str) -> str:
    name = PurePosixPath(value.replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name or "document"


class LocalStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        settings.ensure_dirs()

    def _document_dir(self, document_id: str) -> Path:
        try:
            uuid.UUID(document_id)
        except (ValueError, AttributeError) as exc:
            raise DocumentNotFoundError() from exc
        return self.settings.documents_dir / document_id

    def _metadata_path(self, document_id: str) -> Path:
        return self._document_dir(document_id) / "document.json"

    def _read_metadata(self, document_id: str) -> dict[str, Any]:
        path = self._metadata_path(document_id)
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DocumentNotFoundError() from exc

    def document_path(self, document_id: str) -> Path:
        metadata = self._read_metadata(document_id)
        path = self._document_dir(document_id) / metadata["stored_filename"]
        if not path.is_file():
            raise DocumentNotFoundError("The stored document file is missing.")
        return path

    async def save_upload(self, upload: UploadFile, pipeline: ExtractionPipeline) -> DocumentResponse:
        filename = _safe_filename(upload.filename or "")
        suffix = Path(filename).suffix.lower()
        mime_type = SUPPORTED_MIME_TYPES.get(suffix)
        if mime_type is None:
            raise UnsupportedFormatError(
                f"Unsupported format {suffix or 'unknown'}. Supported: {', '.join(sorted(SUPPORTED_MIME_TYPES))}."
            )

        document_id = str(uuid.uuid4())
        directory = self._document_dir(document_id)
        directory.mkdir(parents=True, exist_ok=False)
        temp_path = directory / f"upload{suffix}.partial"
        final_path = directory / f"source{suffix}"
        digest = hashlib.sha256()
        size = 0
        try:
            with temp_path.open("xb") as output:
                while chunk := await upload.read(1024 * 1024):
                    size += len(chunk)
                    if size > self.settings.max_upload_bytes:
                        raise FileTooLargeError(
                            f"Upload exceeds the configured {self.settings.max_upload_bytes // (1024 * 1024)} MB limit."
                        )
                    digest.update(chunk)
                    output.write(chunk)
            if size == 0:
                raise EmptyFileError()
            os.replace(temp_path, final_path)
            inspection = pipeline.inspect(final_path)
            pages = inspection.get("pages", [])
            metadata = {
                "id": document_id,
                "document_id": document_id,
                "filename": filename,
                "name": filename,
                "mime_type": mime_type,
                "size_bytes": size,
                "sha256": digest.hexdigest(),
                "kind": inspection["kind"],
                "page_count": inspection["page_count"],
                "pages": pages,
                "width": pages[0].get("width") if pages else None,
                "height": pages[0].get("height") if pages else None,
                "page_width": pages[0].get("width") if pages else None,
                "page_height": pages[0].get("height") if pages else None,
                "stored_filename": final_path.name,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "status": "ready",
                "warnings": inspection.get("warnings", []),
            }
            (directory / "document.json").write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return DocumentResponse.model_validate(
                {key: value for key, value in metadata.items() if key != "stored_filename"}
            )
        except Exception:
            for path in (temp_path, final_path):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
            try:
                directory.rmdir()
            except OSError:
                pass
            raise
        finally:
            await upload.close()

    def get_document(self, document_id: str) -> DocumentResponse:
        metadata = self._read_metadata(document_id)
        self.document_path(document_id)
        return DocumentResponse.model_validate(
            {key: value for key, value in metadata.items() if key != "stored_filename"}
        )

    def delete_document(self, document_id: str) -> None:
        directory = self._document_dir(document_id)
        self._read_metadata(document_id)
        for path in directory.iterdir():
            if path.is_file():
                path.unlink()
        directory.rmdir()

    def write_export(self, response: ExportResponse, content: bytes) -> Path:
        directory = self.settings.exports_dir
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{response.export_id}.{response.format}"
        temp_path = path.with_suffix(path.suffix + ".partial")
        try:
            with temp_path.open("xb") as output:
                output.write(content)
            os.replace(temp_path, path)
        except OSError:
            temp_path.unlink(missing_ok=True)
            raise
        return path

    def export_path(self, export_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f-]{36}", export_id):
            raise ExportNotFoundError()
        matches = list(self.settings.exports_dir.glob(f"{export_id}.*"))
        files = [path for path in matches if path.is_file() and not path.name.endswith(".partial")]
        if len(files) != 1:
            raise ExportNotFoundError()
        path = files[0]
        if path.stat().st_mtime < datetime.now().timestamp() - self.settings.export_ttl_seconds:
            path.unlink(missing_ok=True)
            raise ExportNotFoundError("The export has expired.")
        return path


__all__ = ["LocalStore", "SUPPORTED_MIME_TYPES"]
