import { describe, expect, it } from "vitest";
import {
  boxToPixels,
  formatBytes,
  formatDuration,
  normalizeCapabilities,
  normalizeDocument,
  normalizeJob,
  normalizeResult,
  parseBoundingBox,
  parseErrorBody,
} from "./normalize";

describe("parseBoundingBox", () => {
  it("reads object form from the Python engine", () => {
    expect(parseBoundingBox({ x: 0.1, y: 0.2, width: 0.3, height: 0.4 })).toEqual({
      x: 0.1,
      y: 0.2,
      width: 0.3,
      height: 0.4,
    });
  });

  it("reads canonical array form", () => {
    expect(parseBoundingBox([10, 20, 30, 40])).toEqual({ x: 10, y: 20, width: 30, height: 40 });
  });

  it("reads corner coordinate objects", () => {
    expect(parseBoundingBox({ x1: 0.1, y1: 0.2, x2: 0.4, y2: 0.6 })).toEqual({
      x: 0.1,
      y: 0.2,
      width: 0.3,
      height: 0.4,
    });
  });

  it("returns null for malformed values", () => {
    expect(parseBoundingBox(null)).toBeNull();
    expect(parseBoundingBox([1, 2, 3])).toBeNull();
    expect(parseBoundingBox({ x: 1 })).toBeNull();
  });
});

describe("boxToPixels", () => {
  it("scales normalized boxes to the rendered page surface", () => {
    expect(boxToPixels({ x: 0.1, y: 0.25, width: 0.5, height: 0.2 }, 800, 1000)).toEqual({
      left: 80,
      top: 250,
      width: 400,
      height: 200,
    });
  });

  it("scales pixel-space boxes using the source page dimensions", () => {
    expect(
      boxToPixels({ x: 100, y: 200, width: 300, height: 100 }, 400, 500, "pixels", 800, 1000),
    ).toEqual({ left: 50, top: 100, width: 150, height: 50 });
  });

  it("detects pixel coordinates even when coordinate_space is omitted", () => {
    expect(boxToPixels({ x: 100, y: 200, width: 300, height: 100 }, 400, 500, "normalized", 800, 1000)).toEqual({
      left: 50,
      top: 100,
      width: 150,
      height: 50,
    });
  });
});

describe("normalizeCapabilities", () => {
  it("normalizes engine advertised formats and limits", () => {
    const result = normalizeCapabilities({
      supported_formats: [".PNG", "jpg", ".pdf", "pdf"],
      max_file_size_mb: 25,
      extraction_types: ["image_ocr"],
      ocr_languages: ["eng"],
      export_formats: ["json", "csv"],
      features: { tables: true },
    });
    expect(result.formats).toEqual(["png", "jpg", "pdf"]);
    expect(result.maxFileSizeBytes).toBe(25 * 1024 * 1024);
    expect(result.extractionTypes).toEqual(["image_ocr"]);
    expect(result.ocrLanguages).toEqual(["eng"]);
    expect(result.features).toEqual({ tables: true });
  });
});

describe("normalizeDocument / normalizeJob", () => {
  it("requires a real id rather than fabricating one", () => {
    expect(() => normalizeDocument({ filename: "report.png" })).toThrow(/missing an id/);
    expect(() => normalizeJob({ status: "completed" })).toThrow(/missing job_id/);
  });

  it("normalizes alternate wire keys", () => {
    expect(normalizeDocument({ document_id: "doc-1", filename: "a.png", size_bytes: 2048 })).toMatchObject({
      id: "doc-1",
      name: "a.png",
      sizeBytes: 2048,
    });
    expect(normalizeJob({ id: "job-1", status: "processing", progress: 0.45, errors: ["oops"] })).toMatchObject({
      jobId: "job-1",
      status: "running",
      progress: 45,
      error: "oops",
    });
  });
});

describe("normalizeResult", () => {
  it("maps engine element records into typed text, tables, charts and evidence", () => {
    const result = normalizeResult({
      job_id: "job-42",
      document_id: "doc-7",
      coordinate_space: "normalized",
      page_width: 1000,
      page_height: 2000,
      duration_ms: 1234,
      warnings: ["low confidence"],
      errors: ["page 2 skipped"],
      elements: [
        {
          id: "el-text",
          type: "text",
          page: 1,
          bbox: { x: 0.1, y: 0.1, width: 0.4, height: 0.05 },
          original_value: "Quarterly Report",
          normalized_value: "Quarterly Report",
          extraction_method: "ocr",
          confidence: 0.94,
          provenance: "extracted",
        },
        {
          id: "el-table",
          type: "table",
          page: 1,
          bbox: { x: 0.05, y: 0.2, width: 0.9, height: 0.3 },
          normalized_value: JSON.stringify({ rows: [["Item", "Total"], ["A", "10"]] }),
          confidence: 0.88,
          provenance: "extracted",
        },
        {
          id: "el-chart",
          type: "chart",
          page: 2,
          bbox: { x: 0.1, y: 0.5, width: 0.5, height: 0.3 },
          data: { chart_type: "bar", labels: ["Q1", "Q2"], series: [{ name: "Sales", values: [10, 20], estimated: [false, true] }] },
          confidence: 0.72,
          provenance: "reconstructed",
          warnings: ["axis estimated"],
        },
      ],
    });

    expect(result.jobId).toBe("job-42");
    expect(result.documentId).toBe("doc-7");
    expect(result.pageWidth).toBe(1000);
    expect(result.pageHeight).toBe(2000);
    expect(result.errors).toEqual(["page 2 skipped"]);
    expect(result.text).toHaveLength(1);
    expect(result.text[0]).toMatchObject({
      id: "el-text",
      text: "Quarterly Report",
      page: 1,
      confidence: 94,
      method: "ocr",
    });
    expect(result.tables).toHaveLength(1);
    expect(result.tables[0]?.rows).toEqual([["Item", "Total"], ["A", "10"]]);
    expect(result.charts).toHaveLength(1);
    expect(result.charts[0]).toMatchObject({ chartType: "bar", title: null });
    expect(result.charts[0]?.series[0]).toEqual({ name: "Sales", values: [10, 20], estimated: [false, true] });
    expect(result.evidence).toHaveLength(3);
    expect(result.evidence[2]?.elementId).toBe("el-chart");
    expect(result.evidence[2]?.warnings).toEqual(["axis estimated"]);
  });
});

describe("parseErrorBody and formatters", () => {
  it("formats FastAPI validation detail arrays", () => {
    expect(
      parseErrorBody({
        detail: [{ loc: ["query", "document_id"], msg: "Field required" }],
      }),
    ).toBe("query.document_id: Field required");
  });

  it("formats bytes and durations", () => {
    expect(formatBytes(null)).toBe("—");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatDuration(450)).toBe("450 ms");
    expect(formatDuration(2500)).toBe("2.50 s");
  });
});
