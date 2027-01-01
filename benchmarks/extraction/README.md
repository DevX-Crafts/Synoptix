# Synoptix Extraction Benchmarks

This directory contains reproducible benchmark fixtures and a local runner for the extraction engine.
Benchmarks use generated documents and real OCR/PDF/image processing; they do not contain canned
extraction results.

## Run

```sh
uv sync --project services/extraction-engine --extra benchmark
uv run --project services/extraction-engine python benchmarks/extraction/run_benchmarks.py
```

The runner writes `benchmarks/extraction/results/latest.json`. Results include the environment,
processing duration, OCR availability, and measured values. A missing Tesseract installation
or English language pack is reported as a skip, not as an extraction success.

## Metrics

- OCR text: exact expected-text match and character error rate (Levenshtein distance / reference length).
- PDF: native text and OCR page source availability.
- Tables: structural detection coverage. Borderless-table structure is reported as a hypothesis.
- Charts: candidate detection coverage only. Numeric series are not benchmarked until axis calibration
  is implemented.

Generated fixture inputs are reproducible. Ground-truth values are explicit in
`benchmarks/extraction/ground_truth.json`.
