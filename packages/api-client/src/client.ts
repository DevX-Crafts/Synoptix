import type {
  CapabilitiesResponse,
  CreateExportRequest,
  CreateExtractionRequest,
  DocumentResponse,
  ExportResponse,
  ExtractionJobResponse,
  ExtractionResultResponse,
  HealthResponse,
} from "@synoptix/types";
import { ApiError, isAbortError } from "./errors";
import { normalizeCapabilities, normalizeDocument, normalizeJob, normalizeResult, parseErrorBody } from "./normalize";
import type { DocumentRecord, EngineCapabilities, ExtractionJob, ExtractionResult } from "@synoptix/types";

export interface SynoptixClientOptions {
  baseUrl?: string;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

export interface UploadProgress {
  loaded: number;
  total: number;
  percent: number;
}

export interface PollOptions {
  intervalMs?: number;
  signal?: AbortSignal;
  onUpdate?: (job: ExtractionJob) => void;
}

export const DEFAULT_ENGINE_URL = "http://127.0.0.1:8000";

function resolveBaseUrl(explicit?: string): string {
  const candidate =
    explicit ??
    (typeof process !== "undefined"
      ? process.env.NEXT_PUBLIC_SYNOPTIX_ENGINE_URL ?? process.env.SYNOPTIX_ENGINE_URL
      : undefined) ??
    DEFAULT_ENGINE_URL;
  return candidate.replace(/\/+$/, "");
}

export class SynoptixClient {
  readonly baseUrl: string;
  readonly timeoutMs: number;
  private readonly fetchImpl: typeof fetch | undefined;

  constructor(options: SynoptixClientOptions = {}) {
    this.baseUrl = resolveBaseUrl(options.baseUrl);
    this.timeoutMs = options.timeoutMs ?? 120_000;
    this.fetchImpl = options.fetchImpl;
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    signal?: AbortSignal,
  ): Promise<T> {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(new ApiError("Request timed out", "TIMEOUT")), this.timeoutMs);
    const onAbort = () => controller.abort(signal?.reason);
    if (signal) {
      if (signal.aborted) {
        clearTimeout(timeout);
        throw new ApiError("Request cancelled", "ABORTED");
      }
      signal.addEventListener("abort", onAbort, { once: true });
    }

    try {
      const doFetch = this.fetchImpl ?? globalThis.fetch;
      const response = await doFetch(`${this.baseUrl}${path}`, {
        ...init,
        signal: controller.signal,
        headers: {
          Accept: "application/json",
          ...init.headers,
        },
      });

      const text = await response.text();
      let parsed: unknown = null;
      if (text) {
        try {
          parsed = JSON.parse(text);
        } catch {
          parsed = text;
        }
      }

      if (!response.ok) {
        throw new ApiError(
          parseErrorBody(parsed),
          response.status === 422 ? "VALIDATION_ERROR" : "HTTP_ERROR",
          response.status,
          parsed,
        );
      }
      if (parsed === null) {
        throw new ApiError("The extraction engine returned an empty response.", "BAD_RESPONSE", response.status);
      }
      return parsed as T;
    } catch (error) {
      if (isAbortError(error)) {
        if (signal?.aborted) throw new ApiError("Request cancelled", "ABORTED");
        throw new ApiError("Request timed out contacting the local engine", "TIMEOUT");
      }
      if (error instanceof ApiError) throw error;
      throw new ApiError(
        `Cannot reach the Synoptix engine at ${this.baseUrl}. Start the local engine and retry.`,
        "CONNECTION_FAILED",
        null,
        error,
      );
    } finally {
      clearTimeout(timeout);
      if (signal) signal.removeEventListener("abort", onAbort);
    }
  }

  async getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return this.request<HealthResponse>("/api/v1/health", {}, signal);
  }

  async getCapabilities(signal?: AbortSignal): Promise<EngineCapabilities> {
    const raw = await this.request<CapabilitiesResponse>("/api/v1/capabilities", {}, signal);
    return normalizeCapabilities(raw);
  }

  async uploadDocument(
    file: File | Blob,
    options: { name?: string; signal?: AbortSignal; onProgress?: (p: UploadProgress) => void } = {},
  ): Promise<DocumentRecord> {
    const form = new FormData();
    const filename = options.name ?? ("name" in file && typeof file.name === "string" ? file.name : "document");
    form.append("file", file, filename);
    if (options.name) form.append("name", options.name);

    // XMLHttpRequest provides real upload progress events in browsers.
    if (typeof XMLHttpRequest !== "undefined" && options.onProgress) {
      try {
        const raw = await this.uploadWithProgress(form, options.signal, options.onProgress);
        return normalizeDocument(raw, filename);
      } catch (error) {
        if (isAbortError(error)) throw new ApiError("Upload cancelled", "ABORTED");
        if (error instanceof ApiError) throw error;
        throw new ApiError(
          `Cannot reach the Synoptix engine at ${this.baseUrl}. Start the local engine and retry.`,
          "CONNECTION_FAILED",
          null,
          error,
        );
      }
    }

    const raw = await this.request<DocumentResponse>(
      "/api/v1/documents",
      { method: "POST", body: form },
      options.signal,
    );
    return normalizeDocument(raw, filename);
  }

  private uploadWithProgress(
    form: FormData,
    signal: AbortSignal | undefined,
    onProgress: (p: UploadProgress) => void,
  ): Promise<DocumentResponse> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${this.baseUrl}/api/v1/documents`);
      xhr.responseType = "text";
      xhr.timeout = this.timeoutMs;

      const cleanup = () => signal?.removeEventListener("abort", onAbort);
      const onAbort = () => {
        xhr.abort();
        cleanup();
        reject(new ApiError("Upload cancelled", "ABORTED"));
      };
      if (signal) {
        if (signal.aborted) {
          reject(new ApiError("Upload cancelled", "ABORTED"));
          return;
        }
        signal.addEventListener("abort", onAbort, { once: true });
      }

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          onProgress({
            loaded: event.loaded,
            total: event.total,
            percent: Math.min(100, Math.round((event.loaded / event.total) * 100)),
          });
        }
      };
      xhr.onload = () => {
        cleanup();
        let parsed: unknown = null;
        try {
          parsed = JSON.parse(xhr.responseText);
        } catch {
          parsed = xhr.responseText;
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress({ loaded: 1, total: 1, percent: 100 });
          resolve(parsed as DocumentResponse);
        } else {
          reject(
            new ApiError(
              parseErrorBody(parsed),
              xhr.status === 422 ? "VALIDATION_ERROR" : "HTTP_ERROR",
              xhr.status,
              parsed,
            ),
          );
        }
      };
      xhr.onerror = () => {
        cleanup();
        reject(new ApiError(`Cannot reach the Synoptix engine at ${this.baseUrl}.`, "CONNECTION_FAILED"));
      };
      xhr.ontimeout = () => {
        cleanup();
        reject(new ApiError("Upload timed out", "TIMEOUT"));
      };
      xhr.onabort = () => {
        cleanup();
        reject(new ApiError("Upload cancelled", "ABORTED"));
      };
      xhr.send(form);
    });
  }

  async getDocument(documentId: string, signal?: AbortSignal): Promise<DocumentRecord> {
    const raw = await this.request<DocumentResponse>(
      `/api/v1/documents/${encodeURIComponent(documentId)}`,
      {},
      signal,
    );
    return normalizeDocument(raw);
  }

  async deleteDocument(documentId: string, signal?: AbortSignal): Promise<void> {
    await this.request<unknown>(
      `/api/v1/documents/${encodeURIComponent(documentId)}`,
      { method: "DELETE" },
      signal,
    );
  }

  /** Negotiates JSON-body and query-parameter FastAPI signatures via 422 fallback. */
  private async postWithQueryFallback<T>(
    path: string,
    payload: Record<string, unknown>,
    query: Record<string, string | undefined>,
    signal?: AbortSignal,
  ): Promise<T> {
    try {
      return await this.request<T>(
        path,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
        signal,
      );
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 422) throw error;
      const detail = parseErrorBody(error.details ?? error.message);
      if (!/query|field required|missing/i.test(detail)) throw error;
      const params = new URLSearchParams();
      for (const [key, value] of Object.entries(query)) {
        if (value !== undefined && value !== "") params.set(key, value);
      }
      return this.request<T>(`${path}?${params.toString()}`, { method: "POST" }, signal);
    }
  }

  async createExtraction(payload: CreateExtractionRequest, signal?: AbortSignal): Promise<ExtractionJob> {
    const options = payload.options ?? {};
    const preprocessing = options.preprocessing ?? {};
    const raw = await this.postWithQueryFallback<ExtractionJobResponse>(
      "/api/v1/extractions",
      payload as unknown as Record<string, unknown>,
      {
        document_id: payload.document_id,
        extraction_type: payload.extraction_type,
        languages: options.languages?.join(","),
        pages: options.pages?.join(","),
        extract_text: options.extract_text === undefined ? undefined : String(options.extract_text),
        extract_tables: options.extract_tables === undefined ? undefined : String(options.extract_tables),
        extract_charts: options.extract_charts === undefined ? undefined : String(options.extract_charts),
        deskew: preprocessing.deskew === undefined ? undefined : String(preprocessing.deskew),
        denoise: preprocessing.denoise === undefined ? undefined : String(preprocessing.denoise),
        contrast_enhance:
          preprocessing.contrast_enhance === undefined ? undefined : String(preprocessing.contrast_enhance),
      },
      signal,
    );
    return normalizeJob(raw);
  }

  async getExtraction(jobId: string, signal?: AbortSignal): Promise<ExtractionJob> {
    const raw = await this.request<ExtractionJobResponse>(
      `/api/v1/extractions/${encodeURIComponent(jobId)}`,
      {},
      signal,
    );
    return normalizeJob(raw);
  }

  async getExtractionResult(jobId: string, signal?: AbortSignal): Promise<ExtractionResult> {
    const raw = await this.request<ExtractionResultResponse>(
      `/api/v1/extractions/${encodeURIComponent(jobId)}/result`,
      {},
      signal,
    );
    return normalizeResult(raw);
  }

  async cancelExtraction(jobId: string, signal?: AbortSignal): Promise<ExtractionJob> {
    const raw = await this.request<ExtractionJobResponse>(
      `/api/v1/extractions/${encodeURIComponent(jobId)}/cancel`,
      { method: "POST" },
      signal,
    );
    return normalizeJob(raw);
  }

  async createExport(payload: CreateExportRequest, signal?: AbortSignal): Promise<ExportResponse> {
    return this.postWithQueryFallback<ExportResponse>(
      "/api/v1/exports",
      payload as unknown as Record<string, unknown>,
      {
        job_id: payload.job_id,
        document_id: payload.document_id,
        export_format: payload.format,
      },
      signal,
    );
  }

  /** Poll until completion, failure or cancellation. Never fabricates a result. */
  async pollExtraction(jobId: string, options: PollOptions = {}): Promise<ExtractionJob> {
    const intervalMs = options.intervalMs ?? 750;
    let job = await this.getExtraction(jobId, options.signal);
    options.onUpdate?.(job);

    while (job.status === "queued" || job.status === "running") {
      await new Promise<void>((resolve, reject) => {
        if (options.signal?.aborted) {
          reject(new ApiError("Polling cancelled", "ABORTED"));
          return;
        }
        const timer = setTimeout(() => {
          options.signal?.removeEventListener("abort", onAbort);
          resolve();
        }, intervalMs);
        const onAbort = () => {
          clearTimeout(timer);
          reject(new ApiError("Polling cancelled", "ABORTED"));
        };
        options.signal?.addEventListener("abort", onAbort, { once: true });
      });
      job = await this.getExtraction(jobId, options.signal);
      options.onUpdate?.(job);
    }
    return job;
  }
}

export { ApiError } from "./errors";
export {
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
