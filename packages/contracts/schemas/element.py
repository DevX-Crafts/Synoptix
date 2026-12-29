"""Element JSON Schema document."""

import json
from pathlib import Path

ElementIdSchema = json.loads(Path(__file__).with_name("element.schema.json").read_text(encoding="utf-8"))
