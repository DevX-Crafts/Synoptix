import type {
  ApiErrorBody,
  BoundingBox,
  CapabilitiesResponse,
  ChartSeries,
  CoordinateSpace,
  DocumentRecord,
  DocumentResponse,
  EngineCapabilities,
  EvidenceRecord,
  ExtractionJob,
  ExtractionJobResponse,
  ExtractionResult,
  ExtractionResultResponse,
  ExtractedChart,
  ExtractedTable,
  JobStatus,
  PageDescriptor,
  TableCell,
  TextElement,
} from "@synoptix/types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0 ? value.trim() : null;
}

function asNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "" && Number.isFinite(Number(value))) {
    return Number(value);
  }
  return null;
}

function asBoolean(value: unknown): boolean {
  return value === true;
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === "string" && item.trim() !== "");
}

function asConfidence(value: unknown): number | null {
  const n = asNumber(value);
  if (n === null) return null;
  // Accept both 0..1 and 0..100 scales.
  return n >= 0 && n <= 100 ? (n <= 1 ? n * 100 : n) : null;
}

function asProgress(value: unknown): number {
  const n = asNumber(value);
  if (n === null) return 0;
  const pct = n >= 0 && n <= 1 ? n * 100 : n;
  return Math.max(0, Math.min(100, Math.round(pct)));
}

function asStatus(value: unknown): JobStatus {
  const s = asString(value)?.toLowerCase();
  if (
    s === "queued" ||
    s === "pending" ||
    s === "running" ||
    s === "processing" ||
    s === "completed" ||
    s === "succeeded" ||
    s === "done" ||
    s === "failed" ||
    s === "error" ||
    s === "cancelled" ||
    s === "canceled"
  ) {
    if (s === "pending") return "queued";
    if (s === "processing") return "running";
    if (s === "succeeded" || s === "done") return "completed";
    if (s === "error") return "failed";
    if (s === "canceled") return "cancelled";
    return s;
  }
  return "queued";
}

export function parseBoundingBox(value: unknown): BoundingBox | null {
  // Support canonical [x, y, width, height] arrays and {x, y, width, height} objects.
  if (Array.isArray(value)) {
    const nums = value.map(asNumber);
    if (nums.length === 4 && nums.every((n) => n !== null)) {
      const [x, y, width, height] = nums as [number, number, number, number];
      return { x, y, width: Math.max(0, width), height: Math.max(0, height) };
    }
    return null;
  }
  if (!isRecord(value)) return null;
  const x = asNumber(value.x ?? value.left ?? value.x0 ?? value.x1);
  const y = asNumber(value.y ?? value.top ?? value.y0 ?? value.y1);
  const w = asNumber(value.width ?? value.w);
  const h = asNumber(value.height ?? value.h);
  if (x !== null && y !== null && w !== null && h !== null && w >= 0 && h >= 0) {
    return { x, y, width: w, height: h };
  }
  const x2 = asNumber(value.x2 ?? value.right);
  const y2 = asNumber(value.y2 ?? value.bottom);
  if (x !== null && y !== null && x2 !== null && y2 !== null) {
    const round = (n: number) => Math.round(n * 1e6) / 1e6;
    return { x, y, width: Math.max(0, round(x2 - x)), height: Math.max(0, round(y2 - y)) };
  }
  return null;
}

export function parseErrorBody(body: unknown): string {
  if (typeof body === "string" && body.trim()) return body.trim();
  if (!isRecord(body)) return "The extraction engine returned an error.";
  const err = body as ApiErrorBody;
  if (typeof err.detail === "string") return err.detail;
  if (Array.isArray(err.detail)) {
    return err.detail
      .map((item) => (item.loc ? `${item.loc.join(".")}: ${item.msg ?? "invalid"}` : item.msg))
      .filter(Boolean)
      .join("; ");
  }
  return asString(err.message) ?? asString(err.error) ?? "The extraction engine returned an error.";
}

export function normalizeCapabilities(raw: CapabilitiesResponse): EngineCapabilities {
  const formatList = raw.supported_formats ?? raw.formats ?? [];
  const formats = Array.from(
    new Set(
      formatList
        .map((f) => f.replace(/^\./, "").toLowerCase().trim())
        .filter((f) => /^[a-z0-9]+$/.test(f)),
    ),
  );
  const maxFileSizeBytes =
    asNumber(raw.max_file_size_bytes) ??
    (raw.max_file_size_mb !== undefined ? (asNumber(raw.max_file_size_mb) ?? 0) * 1024 * 1024 : null);

  const features: Record<string, boolean> = {};
  if (isRecord(raw.features)) {
    for (const [key, value] of Object.entries(raw.features)) {
      features[key] = asBoolean(value) || value === "true";
    }
  }

  return {
    formats,
    maxFileSizeBytes: maxFileSizeBytes && maxFileSizeBytes > 0 ? maxFileSizeBytes : null,
    extractionTypes: asStringArray(raw.extraction_types ?? raw.supported_extraction_types),
    ocrLanguages: asStringArray(raw.ocr_languages ?? raw.supported_languages),
    features,
    raw,
  };
}

export function normalizeDocument(raw: DocumentResponse, fallbackName?: string): DocumentRecord {
  const id = asString(raw.id) ?? asString(raw.document_id);
  if (!id) throw new Error("Document response is missing an id.");
  const name = asString(raw.filename) ?? asString(raw.name) ?? fallbackName ?? "Untitled document";
  const size = asNumber(raw.size_bytes) ?? asNumber(raw.size) ?? null;
  const pageCount = asNumber(raw.page_count) ?? asNumber(raw.pages) ?? 0;
  const width = asNumber(raw.page_width) ?? asNumber(raw.width) ?? null;
  const height = asNumber(raw.page_height) ?? asNumber(raw.height) ?? null;
  return {
    id,
    name,
    sizeBytes: size,
    mimeType: asString(raw.mime_type) ?? asString(raw.content_type),
    pageCount,
    pageWidth: width,
    pageHeight: height,
    createdAt: asString(raw.created_at),
    previewUrl: asString(raw.file_url) ?? asString(raw.preview_url) ?? asString(raw.url),
  };
}

export function normalizeJob(raw: ExtractionJobResponse): ExtractionJob {
  const jobId = asString(raw.job_id) ?? asString(raw.id);
  if (!jobId) throw new Error("Extraction job response is missing job_id.");
  return {
    jobId,
    documentId: asString(raw.document_id) ?? "",
    status: asStatus(raw.status),
    progress: asProgress(raw.progress),
    stage: asString(raw.stage) ?? asString(raw.current_stage),
    message: asString(raw.message),
    error:
      asString(raw.error) ??
      asString(raw.error_message) ??
      (Array.isArray(raw.errors) && raw.errors.length > 0
        ? asStringArray(raw.errors).join("; ") || null
        : null),
    createdAt: asString(raw.created_at),
    updatedAt: asString(raw.updated_at),
    completedAt: asString(raw.completed_at),
    durationMs: asNumber(raw.duration_ms),
    warnings: asStringArray(raw.warnings),
  };
}

function pickText(item: unknown, index: number): TextElement | null {
  if (typeof item === "string") {
    return item.trim()
      ? {
          id: `text-${index}`,
          text: item,
          page: 1,
          bbox: null,
          confidence: null,
          method: null,
        }
      : null;
  }
  if (!isRecord(item)) return null;
  const text =
    asString(item.text) ??
    asString(item.content) ??
    asString(item.value) ??
    asString(item.normalized_value) ??
    asString(item.original_value);
  if (text === null) return null;
  return {
    id: asString(item.id) ?? `text-${index}`,
    text,
    page: asNumber(item.page) ?? asNumber(item.page_number) ?? 1,
    bbox: parseBoundingBox(item.bbox ?? item.box ?? item.bounding_box),
    confidence: asConfidence(item.confidence),
    method: asString(item.method) ?? asString(item.extraction_method),
  };
}

function cellText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (isRecord(value)) {
    return asString(value.text) ?? asString(value.value) ?? asString(value.content) ?? "";
  }
  return "";
}

function parseElementPayload(item: Record<string, unknown>): Record<string, unknown> {
  for (const key of ["data", "table", "chart", "normalized_value", "original_value"]) {
    const candidate = item[key];
    if (isRecord(candidate)) return candidate;
    if (typeof candidate === "string") {
      try {
        const parsed: unknown = JSON.parse(candidate);
        if (isRecord(parsed)) return parsed;
        if (Array.isArray(parsed)) return { rows: parsed };
      } catch {
        // Not JSON — treat as plain text.
      }
    }
  }
  return item;
}

function pickTable(item: unknown, index: number): ExtractedTable | null {
  if (!isRecord(item)) return null;
  const payload = parseElementPayload(item);
  const rawRows = payload.rows ?? payload.data ?? payload.cells ?? item.rows ?? item.data ?? item.cells;
  if (!Array.isArray(rawRows)) return null;
  const rows: string[][] = rawRows.map((row) =>
    Array.isArray(row) ? row.map(cellText) : isRecord(row) ? Object.values(row).map(cellText) : [cellText(row)],
  );
  const cells: TableCell[] = [];
  if (Array.isArray(item.cells) && item.cells.length > 0 && isRecord(item.cells[0])) {
    for (const c of item.cells) {
      if (!isRecord(c)) continue;
      const r = asNumber(c.row);
      const col = asNumber(c.col ?? c.column);
      if (r === null || col === null) continue;
      cells.push({
        row: r,
        col,
        value: cellText(c.value ?? c.text),
        confidence: asConfidence(c.confidence),
        bbox: parseBoundingBox(c.bbox ?? c.box ?? c.bounding_box),
      });
    }
  }
  return {
    id: asString(item.id) ?? `table-${index}`,
    page: asNumber(item.page) ?? asNumber(item.page_number) ?? 1,
    bbox: parseBoundingBox(item.bbox ?? item.box ?? item.bounding_box),
    rows,
    rowHeaders: asStringArray(payload.row_headers ?? item.row_headers),
    colHeaders: asStringArray(payload.column_headers ?? payload.col_headers ?? item.column_headers ?? item.col_headers),
    confidence: asConfidence(item.confidence),
    cells,
  };
}

function pickChart(item: unknown, index: number): ExtractedChart | null {
  if (!isRecord(item)) return null;
  const payload = parseElementPayload(item);
  const rawSeries = payload.series ?? payload.data_series ?? item.series ?? item.data_series;
  const series: ChartSeries[] = [];
  if (Array.isArray(rawSeries)) {
    for (const s of rawSeries) {
      if (typeof s === "number") {
        series.push({ name: "Series", values: [s], estimated: [] });
      } else if (isRecord(s)) {
        const values = Array.isArray(s.values)
          ? s.values.map((v) => (isRecord(v) ? asNumber(v.value) : typeof v === "number" ? v : null))
          : [];
        const estimated = Array.isArray(s.estimated)
          ? s.estimated.map(asBoolean)
          : values.map(() => false);
        series.push({
          name: asString(s.name) ?? asString(s.label) ?? `Series ${series.length + 1}`,
          values,
          estimated,
        });
      }
    }
  }
  return {
    id: asString(item.id) ?? `chart-${index}`,
    page: asNumber(item.page) ?? asNumber(item.page_number) ?? 1,
    bbox: parseBoundingBox(item.bbox ?? item.box ?? item.bounding_box),
    chartType: asString(payload.chart_type) ?? asString(item.chart_type) ?? asString(item.type),
    title: asString(payload.title) ?? asString(item.title),
    labels: asStringArray(payload.labels ?? payload.categories ?? item.labels ?? item.categories),
    series,
    confidence: asConfidence(item.confidence),
  };
}

function pickEvidence(item: unknown, index: number): EvidenceRecord | null {
  if (!isRecord(item)) return null;
  return {
    id: asString(item.id) ?? `evidence-${index}`,
    elementType: asString(item.element_type) ?? asString(item.type),
    elementId: asString(item.id) ?? asString(item.element_id) ?? asString(item.target_id),
    page: asNumber(item.page) ?? asNumber(item.page_number) ?? 1,
    bbox: parseBoundingBox(item.bbox ?? item.box ?? item.bounding_box),
    method: asString(item.method) ?? asString(item.extraction_method),
    confidence: asConfidence(item.confidence),
    provenance: asString(item.provenance) ?? asString(item.source),
    warnings: asStringArray(item.warnings),
  };
}

export function normalizeResult(raw: ExtractionResultResponse): ExtractionResult {
  const jobId = asString(raw.job_id) ?? "";
  const documentId = asString(raw.document_id) ?? "";
  const coordinateSpace: CoordinateSpace = raw.coordinate_space === "pixels" ? "pixels" : "normalized";
  const pages: PageDescriptor[] = Array.isArray(raw.pages)
    ? (raw.pages as unknown[])
        .filter(isRecord)
        .map((p, i) => ({
          page: asNumber(p.page) ?? asNumber(p.page_number) ?? i + 1,
          width: asNumber(p.width) ?? undefined,
          height: asNumber(p.height) ?? undefined,
          rotation: asNumber(p.rotation) ?? undefined,
        }))
    : [];

  const elements = Array.isArray(raw.elements) ? raw.elements : [];
  const textItems = Array.isArray(raw.text)
    ? raw.text
    : Array.isArray(raw.blocks)
      ? raw.blocks
      : Array.isArray(raw.paragraphs)
        ? raw.paragraphs
        : elements.filter((item) => {
            if (!isRecord(item)) return false;
            const type = asString(item.type)?.toLowerCase();
            return type === undefined || type === "text" || type === "ocr";
          });
  const tableItems = Array.isArray(raw.tables)
    ? raw.tables
    : elements.filter((item) => isRecord(item) && asString(item.type)?.toLowerCase() === "table");
  const chartItems = Array.isArray(raw.charts)
    ? raw.charts
    : elements.filter((item) => isRecord(item) && asString(item.type)?.toLowerCase() === "chart");
  const evidenceItems = Array.isArray(raw.evidence) ? raw.evidence : elements;

  return {
    jobId,
    documentId,
    coordinateSpace,
    pageWidth: asNumber(raw.page_width) ?? pages[0]?.width ?? null,
    pageHeight: asNumber(raw.page_height) ?? pages[0]?.height ?? null,
    pages,
    durationMs: asNumber(raw.duration_ms),
    warnings: asStringArray(raw.warnings),
    errors: asStringArray(raw.errors),
    metadata: isRecord(raw.metadata) ? raw.metadata : {},
    text: textItems.map(pickText).filter((t): t is TextElement => t !== null),
    tables: tableItems.map(pickTable).filter((t): t is ExtractedTable => t !== null),
    charts: chartItems.map(pickChart).filter((c): c is ExtractedChart => c !== null),
    evidence: evidenceItems.map(pickEvidence).filter((e): e is EvidenceRecord => e !== null),
  };
}

/** Convert a bounding box into pixel coordinates relative to the rendered page element. */
export function boxToPixels(
  box: BoundingBox,
  renderedWidth: number,
  renderedHeight: number,
  coordinateSpace: CoordinateSpace = "normalized",
  sourcePageWidth?: number | null,
  sourcePageHeight?: number | null,
): { left: number; top: number; width: number; height: number } {
  const pixelCoordinates =
    coordinateSpace === "pixels" ||
    box.x > 1 ||
    box.y > 1 ||
    box.x + box.width > 1 ||
    box.y + box.height > 1;

  if (pixelCoordinates) {
    const sx = sourcePageWidth && sourcePageWidth > 0 ? renderedWidth / sourcePageWidth : 1;
    const sy = sourcePageHeight && sourcePageHeight > 0 ? renderedHeight / sourcePageHeight : 1;
    return {
      left: box.x * sx,
      top: box.y * sy,
      width: box.width * sx,
      height: box.height * sy,
    };
  }
  return {
    left: box.x * renderedWidth,
    top: box.y * renderedHeight,
    width: box.width * renderedWidth,
    height: box.height * renderedHeight,
  };
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes)) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${units[unit]}`;
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}
