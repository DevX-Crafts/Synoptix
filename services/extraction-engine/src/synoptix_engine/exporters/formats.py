"""JSON, CSV, and XLSX serialization with spreadsheet formula protection."""

from __future__ import annotations

import base64
import csv
import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from synoptix_engine.core.errors import ExportError, UnsupportedExportFormatError
from synoptix_engine.schemas.api import ExportResponse


def _plain_data(data: Any) -> dict[str, Any]:
    if hasattr(data, "model_dump"):
        value = data.model_dump(mode="json")
    else:
        value = data
    if not isinstance(value, dict):
        raise ExportError("Export data must be a JSON object.")
    return value


def _safe_spreadsheet_value(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    if value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _csv_content(data: dict[str, Any]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(["type", "page", "element_id", "row", "column", "value", "confidence", "provenance"])
    for item in data.get("text", []):
        if isinstance(item, dict):
            writer.writerow(
                [
                    "text",
                    item.get("page"),
                    item.get("id"),
                    "",
                    "",
                    _safe_spreadsheet_value(item.get("text", "")),
                    item.get("confidence"),
                    item.get("provenance", "extracted"),
                ]
            )
    for table in data.get("tables", []):
        if not isinstance(table, dict):
            continue
        for cell in table.get("cells", []):
            if isinstance(cell, dict):
                writer.writerow(
                    [
                        "table",
                        table.get("page"),
                        table.get("id"),
                        cell.get("row"),
                        cell.get("col"),
                        _safe_spreadsheet_value(cell.get("value", "")),
                        cell.get("confidence"),
                        cell.get("provenance", table.get("provenance", "extracted")),
                    ]
                )
    return output.getvalue().encode("utf-8")


def _xlsx_content(data: dict[str, Any]) -> bytes:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise ExportError("XLSX export requires the optional openpyxl dependency.") from exc
    workbook = Workbook()
    text_sheet = workbook.active
    text_sheet.title = "Text"
    text_sheet.append(["Page", "Text", "Confidence", "Method", "Provenance"])
    for item in data.get("text", []):
        if isinstance(item, dict):
            text_sheet.append(
                [
                    item.get("page"),
                    _safe_spreadsheet_value(item.get("text", "")),
                    item.get("confidence"),
                    item.get("method"),
                    item.get("provenance"),
                ]
            )
    table_sheet = workbook.create_sheet("Tables")
    table_sheet.append(["Page", "Table ID", "Row", "Column", "Value", "Confidence", "Provenance"])
    for table in data.get("tables", []):
        if not isinstance(table, dict):
            continue
        for cell in table.get("cells", []):
            if isinstance(cell, dict):
                table_sheet.append(
                    [
                        table.get("page"),
                        table.get("id"),
                        cell.get("row"),
                        cell.get("col"),
                        _safe_spreadsheet_value(cell.get("value", "")),
                        cell.get("confidence"),
                        cell.get("provenance", table.get("provenance")),
                    ]
                )
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def build_export(data: Any, format_name: str, *, include_evidence: bool = True) -> tuple[ExportResponse, bytes]:
    data_dict = _plain_data(data)
    if not include_evidence:
        data_dict["evidence"] = []
        data_dict["elements"] = []
    fmt = format_name.lower()
    if fmt == "json":
        content = json.dumps(data_dict, ensure_ascii=False, indent=2).encode("utf-8")
        mime_type = "application/json"
        encoding = "utf-8"
    elif fmt == "csv":
        content = _csv_content(data_dict)
        mime_type = "text/csv"
        encoding = "utf-8"
    elif fmt == "xlsx":
        content = _xlsx_content(data_dict)
        mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        encoding = "base64"
    else:
        raise UnsupportedExportFormatError(f"Unsupported export format: {format_name}")

    export_id = str(uuid.uuid4())
    filename = f"synoptix-{export_id[:8]}.{fmt}"
    encoded_content = base64.b64encode(content).decode("ascii") if encoding == "base64" else content.decode("utf-8")
    response = ExportResponse(
        export_id=export_id,
        format=fmt,
        export_format=fmt,
        filename=filename,
        mime_type=mime_type,
        content_type=mime_type,
        content=encoded_content,
        encoding=encoding,
        size_bytes=len(content),
        download_url=f"/api/v1/exports/{export_id}/download",
        created_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    )
    return response, content
