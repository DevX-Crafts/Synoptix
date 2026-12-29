/**
 * Synoptix shared domain and wire contract types.
 * Coordinate space: normalized [0..1] fractions of page width/height with
 * origin at the top-left unless a result explicitly declares "pixels".
 */

export const SYNOPTIX_VERSION = "0.1.0";

export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";
export type DocumentStatus = "uploaded" | "processing" | "ready" | "error";
export type CoordinateSpace = "normalized" | "pixels";

export type ExtractionType = "auto" | "full" | "text" | "table" | "chart";
export type ExportFormat = "json" | "csv" | "xlsx" | "markdown";

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface PageDescriptor {
  page: number;
  width?: number;
  height?: number;
  rotation?: number;
}

/** GET /api/v1/health */
export interface HealthResponse {
  status: string;
  version?: string;
  service?: string;
  uptime_seconds?: number;
  [key: string]: unknown;
}

/** GET /api/v1/capabilities (wire shape; aliases handled by the client normalizer) */
export interface CapabilitiesResponse {
  status?: string;
  version?: string;
  supported_formats?: string[];
  formats?: string[];
  max_file_size_bytes?: number;
  max_file_size_mb?: number;
  extraction_types?: string[];
  supported_extraction_types?: string[];
  ocr_languages?: string[];
  supported_languages?: string[];
  features?: Record<string, boolean | string>;
  [key: string]: unknown;
}

/** Normalized capabilities consumed by the UI */
export interface EngineCapabilities {
  formats: string[];
  maxFileSizeBytes: number | null;
  extractionTypes: string[];
  ocrLanguages: string[];
  features: Record<string, boolean>;
  raw: CapabilitiesResponse;
}

/** POST /api/v1/documents response (multipart/form-data: file, optional name) */
export interface DocumentResponse {
  id?: string;
  document_id?: string;
  filename?: string;
  name?: string;
  size_bytes?: number;
  size?: number;
  mime_type?: string;
  content_type?: string;
  page_count?: number;
  pages?: number;
  page_width?: number;
  page_height?: number;
  width?: number;
  height?: number;
  created_at?: string;
  file_url?: string;
  preview_url?: string;
  url?: string;
  [key: string]: unknown;
}

export interface DocumentRecord {
  id: string;
  name: string;
  sizeBytes: number | null;
  mimeType: string | null;
  pageCount: number;
  pageWidth: number | null;
  pageHeight: number | null;
  createdAt: string | null;
  previewUrl: string | null;
}

/** POST /api/v1/extractions request */
export interface PreprocessingOptions {
  deskew?: boolean;
  denoise?: boolean;
  contrast_enhance?: boolean;
  binarize?: boolean;
  [key: string]: unknown;
}

export interface CreateExtractionRequest {
  document_id: string;
  extraction_type?: ExtractionType;
  options?: {
    languages?: string[];
    pages?: number[];
    extract_text?: boolean;
    extract_tables?: boolean;
    extract_charts?: boolean;
    preprocessing?: PreprocessingOptions;
    advanced?: Record<string, unknown>;
    [key: string]: unknown;
  };
}

/** POST /api/v1/extractions and GET /api/v1/extractions/{job_id} */
export interface ExtractionJobResponse {
  job_id?: string;
  id?: string;
  document_id?: string;
  status?: string;
  progress?: number | string;
  stage?: string;
  current_stage?: string;
  message?: string;
  error?: string | null;
  error_message?: string | null;
  created_at?: string;
  updated_at?: string;
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  warnings?: string[];
  [key: string]: unknown;
}

export interface ExtractionJob {
  jobId: string;
  documentId: string;
  status: JobStatus;
  /** 0-100 */
  progress: number;
  stage: string | null;
  message: string | null;
  error: string | null;
  createdAt: string | null;
  updatedAt: string | null;
  completedAt: string | null;
  durationMs: number | null;
  warnings: string[];
}

export interface TextElement {
  id: string;
  text: string;
  page: number;
  bbox: BoundingBox | null;
  confidence: number | null;
  method: string | null;
}

export interface TableCell {
  row: number;
  col: number;
  value: string;
  confidence: number | null;
  bbox: BoundingBox | null;
}

export interface ExtractedTable {
  id: string;
  page: number;
  bbox: BoundingBox | null;
  rows: string[][];
  rowHeaders: string[];
  colHeaders: string[];
  confidence: number | null;
  cells: TableCell[];
}

export interface ChartSeries {
  name: string;
  values: (number | null)[];
  estimated: boolean[];
}

export interface ExtractedChart {
  id: string;
  page: number;
  bbox: BoundingBox | null;
  chartType: string | null;
  title: string | null;
  labels: string[];
  series: ChartSeries[];
  confidence: number | null;
}

export interface EvidenceRecord {
  id: string;
  elementType: string | null;
  elementId: string | null;
  page: number;
  bbox: BoundingBox | null;
  method: string | null;
  confidence: number | null;
  provenance: string | null;
  warnings: string[];
}

/** GET /api/v1/extractions/{job_id}/result */
export interface ExtractionResultResponse {
  job_id?: string;
  document_id?: string;
  status?: string;
  coordinate_space?: CoordinateSpace;
  page_width?: number;
  page_height?: number;
  pages?: PageDescriptor[];
  duration_ms?: number;
  warnings?: string[];
  errors?: string[];
  metadata?: Record<string, unknown>;
  elements?: unknown[];
  text?: unknown[];
  blocks?: unknown[];
  paragraphs?: unknown[];
  tables?: unknown[];
  charts?: unknown[];
  evidence?: unknown[];
  elements?: unknown[];
  [key: string]: unknown;
}

export interface ExtractionResult {
  jobId: string;
  documentId: string;
  coordinateSpace: CoordinateSpace;
  pageWidth: number | null;
  pageHeight: number | null;
  pages: PageDescriptor[];
  durationMs: number | null;
  warnings: string[];
  errors: string[];
  metadata: Record<string, unknown>;
  text: TextElement[];
  tables: ExtractedTable[];
  charts: ExtractedChart[];
  evidence: EvidenceRecord[];
}

/** POST /api/v1/exports */
export interface CreateExportRequest {
  job_id?: string;
  document_id?: string;
  format: ExportFormat;
  include_evidence?: boolean;
  /** Corrected result payload supplied by the user */
  data?: Record<string, unknown>;
}

export interface ExportResponse {
  filename?: string;
  content_type?: string;
  mime_type?: string;
  format?: string;
  export_format?: string;
  content?: unknown;
  encoding?: string;
  download_url?: string;
  [key: string]: unknown;
}

export interface ApiErrorBody {
  detail?: string | Array<{ loc?: unknown[]; msg?: string; type?: string }>;
  message?: string;
  error?: string;
  code?: string;
  [key: string]: unknown;
}

export interface SelectionTarget {
  kind: "text" | "table" | "chart" | "evidence";
  id: string;
  page: number;
  bbox: BoundingBox | null;
}
