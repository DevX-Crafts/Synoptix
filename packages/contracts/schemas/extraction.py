"""Extraction JSON Schema documents."""

import json
from pathlib import Path

ExtractionRequestSchema = json.loads(
    Path(__file__).with_name("extraction-request.schema.json").read_text(encoding="utf-8")
)
ExtractionResultSchema = json.loads(
    Path(__file__).with_name("extraction-result.schema.json").read_text(encoding="utf-8")
)
