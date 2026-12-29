from __future__ import annotations

import csv
import io

from synoptix_engine.exporters import build_export


def test_csv_export_neutralizes_formula_like_text() -> None:
    response, content = build_export(
        {"jobId": "job-1", "text": [{"id": "t1", "page": 1, "text": "=1+1"}], "tables": []},
        "csv",
    )

    rows = list(csv.reader(io.StringIO(content.decode("utf-8"))))
    assert rows[1][5] == "'=1+1"
    assert response.encoding == "utf-8"
    assert response.size_bytes == len(content)
    assert response.download_url.endswith("/download")
