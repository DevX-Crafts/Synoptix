from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

ENGINE_SRC = Path(__file__).parents[1] / "src"
ROOT = Path(__file__).resolve().parents[3]
if str(ENGINE_SRC) not in sys.path:
    sys.path.insert(0, str(ENGINE_SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def ocr_image(tmp_path: Path) -> Path:
    image = Image.new("RGB", (1000, 220), "white")
    draw = ImageDraw.Draw(image)
    draw.text((35, 60), "SYNOPTIX OCR 4821", fill="black", font=ImageFont.load_default(size=46))
    path = tmp_path / "generated-ocr.png"
    image.save(path)
    return path
