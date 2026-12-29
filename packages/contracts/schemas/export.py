"""Export JSON Schema document."""

import json
from pathlib import Path

ExportSchema = json.loads(Path(__file__).with_name("export.schema.json").read_text(encoding="utf-8"))
