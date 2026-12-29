"use client";

import * as React from "react";
import { ApiError, SynoptixClient } from "@synoptix/api-client";
import type {
  CreateExtractionRequest,
  DocumentRecord,
  EngineCapabilities,
  ExtractionJob,
  ExtractionResult,
  HealthResponse,
  JobStatus,
  SelectionTarget,
  UploadProgress,
} from "@synoptix/api-client";
import { useToast } from "@synoptix/ui";

export type EngineConnection = "checking" | "connected" | "unavailable";
export type WorkspaceView = "workspace" | "recent" | "history" | "settings";

export interface DocumentSession {
  record: DocumentRecord;
  /** Local file kept in memory for preview; never uploaded to any cloud. */
  localFile: File | null;
  objectUrl: string | null;
}

export interface UploadTask {
  id: string;
  name: string;
  size: number;
  progress: number;
  status: "uploading" | "done" | "error" | "cancelled";
  error: string | null;
  file: File;
  record: DocumentRecord | null;
}

export interface HistoryEntry {
  jobId: string;
  documentId: string;
  documentName: string;
  status: JobStatus;
  createdAt: string;
  durationMs: number | null;
  error: string | null;
}

export interface WorkspaceSettings {
  engineUrl: string;
  pollIntervalMs: number;
  showOverlays: boolean;
}

export interface ExtractionControlsState {
  extractionType: "auto" | "text" | "table" | "chart";
  languages: string[];
  pages: string;
  extractText: boolean;
  extractTables: boolean;
  extractCharts: boolean;
  deskew: boolean;
  denoise: boolean;
  contrastEnhance: boolean;
  advancedJson: string;
}

const SETTINGS_KEY = "synoptix.settings.v1";
const HISTORY_KEY = "synoptix.history.v1";
const RECENT_KEY = "synoptix.recent.v1";
const EDITS_KEY = "synoptix.edits.v1";

const DEFAULT_SETTINGS: WorkspaceSettings = {
  engineUrl:
    typeof process !== "undefined" && process.env.NEXT_PUBLIC_SYNOPTIX_ENGINE_URL
      ? process.env.NEXT_PUBLIC_SYNOPTIX_ENGINE_URL
      : "http://127.0.0.1:8000",
  pollIntervalMs: 750,
  showOverlays: true,
};

export const DEFAULT_CONTROLS: ExtractionControlsState = {
  extractionType: "auto",
  languages: [],
  pages: "",
  extractText: true,
  extractTables: true,
  extractCharts: true,
  deskew: false,
  denoise: false,
  contrastEnhance: false,
  advancedJson: "",
};

export interface ResultEdits {
  text: Record<string, string>;
  tables: Record<string, string[][]>;
}

interface WorkspaceContextValue {
  client: SynoptixClient;
  settings: WorkspaceSettings;
  updateSettings: (patch: Partial<WorkspaceSettings>) => void;
  connection: EngineConnection;
  connectionError: string | null;
  health: HealthResponse | null;
  capabilities: EngineCapabilities | null;
  refreshEngine: () => Promise<void>;

  view: WorkspaceView;
  setView: (view: WorkspaceView) => void;
  newExtraction: () => void;

  activeDocument: DocumentSession | null;
  recentDocuments: DocumentRecord[];
  uploads: UploadTask[];
  uploadFiles: (files: File[]) => Promise<void>;
  cancelUpload: (id: string) => void;
  retryUpload: (id: string) => Promise<void>;
  removeUpload: (id: string) => void;
  selectDocument: (doc: DocumentRecord, file?: File | null) => Promise<void>;
  removeRecentDocument: (id: string) => Promise<void>;

  controls: ExtractionControlsState;
  setControls: React.Dispatch<React.SetStateAction<ExtractionControlsState>>;
  lastRequest: CreateExtractionRequest | null;
  job: ExtractionJob | null;
  isExtracting: boolean;
  startExtraction: (request?: CreateExtractionRequest) => Promise<void>;
  cancelExtraction: () => Promise<void>;
  retryExtraction: () => Promise<void>;
  loadJob: (jobId: string) => Promise<void>;

  result: ExtractionResult | null;
  edits: ResultEdits;
  setTextEdit: (id: string, value: string) => void;
  setTableCell: (tableId: string, row: number, col: number, value: string) => void;
  resetEdits: () => void;
  getCorrectedResult: () => ExtractionResult | null;

  history: HistoryEntry[];
  clearHistory: () => void;

  selection: SelectionTarget | null;
  setSelection: (target: SelectionTarget | null) => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
  showControls: boolean;
  setShowControls: (v: boolean) => void;
  zoom: number;
  setZoom: (zoom: number) => void;
  setZoomDisplay: React.Dispatch<React.SetStateAction<number>>;
  zoomMode: "manual" | "fit-width" | "fit-page";
  setZoomMode: React.Dispatch<React.SetStateAction<"manual" | "fit-width" | "fit-page">>;
  page: number;
  setPage: React.Dispatch<React.SetStateAction<number>>;
  pageCount: number;
  setPageCount: React.Dispatch<React.SetStateAction<number>>;
}

const WorkspaceContext = React.createContext<WorkspaceContextValue | null>(null);

function readStorage<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeStorage(key: string, value: unknown): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage quota or private mode — workspace still works in memory.
  }
}

function parsePages(input: string): number[] | undefined {
  const trimmed = input.trim();
  if (!trimmed) return undefined;
  const pages = new Set<number>();
  for (const part of trimmed.split(/[,\s]+/)) {
    if (!part) continue;
    const range = part.split("-");
    if (range.length === 2) {
      const start = Number(range[0]);
      const end = Number(range[1]);
      if (Number.isInteger(start) && Number.isInteger(end) && start > 0 && end >= start) {
        for (let p = start; p <= Math.min(end, 500); p += 1) pages.add(p);
      }
    } else if (/^\d+$/.test(part)) {
      pages.add(Number(part));
    }
  }
  return pages.size > 0 ? [...pages].sort((a, b) => a - b) : undefined;
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const { notify } = useToast();
  const [settings, setSettings] = React.useState<WorkspaceSettings>(DEFAULT_SETTINGS);
  const [hydrated, setHydrated] = React.useState(false);
  const [connection, setConnection] = React.useState<EngineConnection>("checking");
  const [connectionError, setConnectionError] = React.useState<string | null>(null);
  const [health, setHealth] = React.useState<HealthResponse | null>(null);
  const [capabilities, setCapabilities] = React.useState<EngineCapabilities | null>(null);

  const [view, setView] = React.useState<WorkspaceView>("workspace");
  const [activeDocument, setActiveDocument] = React.useState<DocumentSession | null>(null);
  const [recentDocuments, setRecentDocuments] = React.useState<DocumentRecord[]>([]);
  const [uploads, setUploads] = React.useState<UploadTask[]>([]);

  const [controls, setControls] = React.useState<ExtractionControlsState>(DEFAULT_CONTROLS);
  const [lastRequest, setLastRequest] = React.useState<CreateExtractionRequest | null>(null);
  const [job, setJob] = React.useState<ExtractionJob | null>(null);
  const [isExtracting, setIsExtracting] = React.useState(false);
  const [result, setResult] = React.useState<ExtractionResult | null>(null);
  const [edits, setEdits] = React.useState<ResultEdits>({ text: {}, tables: {} });
  const [history, setHistory] = React.useState<HistoryEntry[]>([]);

  const [selection, setSelection] = React.useState<SelectionTarget | null>(null);
  const [activeTab, setActiveTab] = React.useState("overview");
  const [showControls, setShowControls] = React.useState(false);
  const [zoom, setZoomRaw] = React.useState(1);
  const [zoomMode, setZoomMode] = React.useState<"manual" | "fit-width" | "fit-page">("fit-page");
  const [page, setPage] = React.useState(1);
  const [pageCount, setPageCount] = React.useState(0);

  const client = React.useMemo(() => new SynoptixClient({ baseUrl: settings.engineUrl }), [settings.engineUrl]);
  const uploadControllers = React.useRef<Map<string, AbortController>>(new Map());
  const extractionController = React.useRef<AbortController | null>(null);
  const engineCheckController = React.useRef<AbortController | null>(null);
  const objectUrls = React.useRef<Set<string>>(new Set());

  // Hydrate persisted workspace preferences from browser local storage.
  React.useEffect(() => {
    const stored = readStorage<Partial<WorkspaceSettings>>(SETTINGS_KEY, {});
    setSettings((prev) => ({ ...prev, ...stored }));
    setRecentDocuments(readStorage<DocumentRecord[]>(RECENT_KEY, []));
    setHistory(readStorage<HistoryEntry[]>(HISTORY_KEY, []));
    setEdits(readStorage<ResultEdits>(EDITS_KEY, { text: {}, tables: {} }));
    setHydrated(true);
  }, []);

  React.useEffect(() => {
    if (hydrated) writeStorage(SETTINGS_KEY, settings);
  }, [settings, hydrated]);
  React.useEffect(() => {
    if (hydrated) writeStorage(RECENT_KEY, recentDocuments);
  }, [recentDocuments, hydrated]);
  React.useEffect(() => {
    if (hydrated) writeStorage(HISTORY_KEY, history);
  }, [history, hydrated]);
  React.useEffect(() => {
    if (hydrated) writeStorage(EDITS_KEY, edits);
  }, [edits, hydrated]);

  React.useEffect(() => {
    const uploads = uploadControllers.current;
    const extraction = extractionController.current;
    const engineCheck = engineCheckController.current;
    const urls = objectUrls.current;
    return () => {
      for (const c of uploads.values()) c.abort();
      extraction?.abort();
      engineCheck?.abort();
      for (const url of urls) URL.revokeObjectURL(url);
      urls.clear();
    };
  }, []);

  const refreshEngine = React.useCallback(async () => {
    engineCheckController.current?.abort();
    const controller = new AbortController();
    engineCheckController.current = controller;
    setConnection("checking");
    setConnectionError(null);
    try {
      const [h, caps] = await Promise.all([
        client.getHealth(controller.signal),
        client.getCapabilities(controller.signal),
      ]);
      if (controller.signal.aborted) return;
      setHealth(h);
      setCapabilities(caps);
      setConnection("connected");
    } catch (error) {
      if (controller.signal.aborted) return;
      setHealth(null);
      setCapabilities(null);
      setConnection("unavailable");
      setConnectionError(error instanceof ApiError ? error.message : "Engine unavailable");
    }
  }, [client]);

  // Kick off the initial async engine health/capabilities check.
  React.useEffect(() => {
    if (hydrated) void refreshEngine();
  }, [hydrated, refreshEngine]);

  const updateSettings = React.useCallback((patch: Partial<WorkspaceSettings>) => {
    setSettings((prev) => ({ ...prev, ...patch }));
  }, []);

  const newExtraction = React.useCallback(() => {
    setActiveDocument((prev) => {
      if (prev?.objectUrl) {
        URL.revokeObjectURL(prev.objectUrl);
        objectUrls.current.delete(prev.objectUrl);
      }
      return null;
    });
    setResult(null);
    setJob(null);
    setSelection(null);
    setEdits({ text: {}, tables: {} });
    setActiveTab("overview");
    setView("workspace");
  }, []);

  const addRecent = React.useCallback((record: DocumentRecord) => {
    setRecentDocuments((prev) => [record, ...prev.filter((d) => d.id !== record.id)].slice(0, 25));
  }, []);

  const setActiveSession = React.useCallback(
    (record: DocumentRecord, file: File | null = null) => {
      setActiveDocument((prev) => {
        if (prev?.objectUrl) {
          URL.revokeObjectURL(prev.objectUrl);
          objectUrls.current.delete(prev.objectUrl);
        }
        const objectUrl = file ? URL.createObjectURL(file) : record.previewUrl;
        if (file && objectUrl) objectUrls.current.add(objectUrl);
        return { record, localFile: file, objectUrl };
      });
      setResult(null);
      setJob(null);
      setSelection(null);
      setActiveTab("overview");
      setPage(1);
      setPageCount(0);
      setZoomMode("fit-page");
      addRecent(record);
      setView("workspace");
    },
    [addRecent],
  );

  const patchUpload = React.useCallback((id: string, patch: Partial<UploadTask>) => {
    setUploads((prev) => prev.map((task) => (task.id === id ? { ...task, ...patch } : task)));
  }, []);

  const uploadSingle = React.useCallback(
    async (task: UploadTask, onProgress?: (p: number) => void) => {
      const controller = new AbortController();
      uploadControllers.current.set(task.id, controller);
      patchUpload(task.id, { status: "uploading", progress: 0, error: null });
      try {
        const record = await client.uploadDocument(task.file, {
          signal: controller.signal,
          onProgress: (p: UploadProgress) => patchUpload(task.id, { progress: p.percent }),
        });
        patchUpload(task.id, { status: "done", progress: 100, record });
        addRecent(record);
        setActiveSession(record, task.file);
        onProgress?.(100);
        notify({ tone: "success", title: "Document uploaded", description: record.name });
      } catch (error) {
        const aborted = error instanceof ApiError && error.isAborted;
        const message = error instanceof Error ? error.message : "Upload failed";
        patchUpload(task.id, {
          status: aborted ? "cancelled" : "error",
          error: aborted ? null : message,
        });
        if (!aborted) notify({ tone: "error", title: "Upload failed", description: message });
      } finally {
        uploadControllers.current.delete(task.id);
      }
    },
    [addRecent, client, notify, patchUpload, setActiveSession],
  );

  const uploadFiles = React.useCallback(
    async (files: File[]) => {
      if (files.length === 0) return;
      if (connection !== "connected" || !capabilities) {
        notify({
          tone: "error",
          title: "Engine unavailable",
          description: "Synoptix requires the local extraction engine to accept documents.",
        });
        return;
      }
      const allowed = new Set(capabilities.formats.map((f) => `.${f}`));
      const tasks: UploadTask[] = [];
      for (const file of files) {
        const ext = file.name.includes(".") ? `.${file.name.split(".").pop()?.toLowerCase()}` : "";
        let error: string | null = null;
        if (!ext || !allowed.has(ext)) {
          error = `Unsupported file type "${ext || "none"}". Supported: ${capabilities.formats.map((f) => `.${f.toUpperCase()}`).join(", ")}`;
        } else if (capabilities.maxFileSizeBytes && file.size > capabilities.maxFileSizeBytes) {
          error = `File is too large (max ${Math.round(capabilities.maxFileSizeBytes / 1024 / 1024)} MB per backend capabilities).`;
        }
        tasks.push({
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
          name: file.name,
          size: file.size,
          progress: 0,
          status: error ? "error" : "uploading",
          error,
          file,
          record: null,
        });
      }
      setUploads((prev) => [...tasks, ...prev].slice(0, 20));
      for (const task of tasks) {
        if (!task.error) await uploadSingle(task);
      }
    },
    [capabilities, connection, notify, uploadSingle],
  );

  const cancelUpload = React.useCallback((id: string) => {
    const controller = uploadControllers.current.get(id);
    if (controller) controller.abort();
    else patchUpload(id, { status: "cancelled" });
  }, [patchUpload]);

  const retryUpload = React.useCallback(
    async (id: string) => {
      const task = uploads.find((t) => t.id === id);
      if (task) await uploadSingle(task);
    },
    [uploads, uploadSingle],
  );

  const removeUpload = React.useCallback((id: string) => {
    uploadControllers.current.get(id)?.abort();
    setUploads((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const selectDocument = React.useCallback(
    async (record: DocumentRecord, file: File | null = null) => {
      if (file) {
        setActiveSession(record, file);
        return;
      }
      try {
        const fresh = await client.getDocument(record.id);
        setActiveSession({ ...record, ...fresh });
      } catch {
        // Allow opening recent metadata with a clear "preview unavailable" state.
        setActiveSession(record);
      }
    },
    [client, setActiveSession],
  );

  const removeRecentDocument = React.useCallback(async (id: string) => {
    try {
      await client.deleteDocument(id);
    } catch (error) {
      notify({
        tone: "warning",
        title: "Could not delete on engine",
        description: error instanceof Error ? error.message : undefined,
      });
    }
    setRecentDocuments((prev) => prev.filter((d) => d.id !== id));
    setActiveDocument((prev) => (prev?.record.id === id ? null : prev));
  }, [client, notify]);

  const appendHistory = React.useCallback((next: ExtractionJob, documentName: string) => {
    setHistory((prev) => {
      const entry: HistoryEntry = {
        jobId: next.jobId,
        documentId: next.documentId,
        documentName,
        status: next.status,
        createdAt: next.createdAt ?? new Date().toISOString(),
        durationMs: next.durationMs,
        error: next.error,
      };
      return [entry, ...prev.filter((e) => e.jobId !== next.jobId)].slice(0, 50);
    });
  }, []);

  const startExtraction = React.useCallback(
    async (request?: CreateExtractionRequest) => {
      const doc = activeDocument?.record;
      if (!doc) return;
      let advanced: Record<string, unknown> = {};
      if (controls.advancedJson.trim()) {
        try {
          const parsed: unknown = JSON.parse(controls.advancedJson);
          if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
            throw new Error("Advanced options must be a JSON object.");
          }
          advanced = parsed as Record<string, unknown>;
        } catch (error) {
          notify({
            tone: "error",
            title: "Invalid advanced options",
            description: error instanceof Error ? error.message : "Expected a JSON object.",
          });
          return;
        }
      }
      const payload: CreateExtractionRequest =
        request ??
        {
          document_id: doc.id,
          extraction_type: controls.extractionType,
          options: {
            languages: controls.languages.length > 0 ? controls.languages : undefined,
            pages: parsePages(controls.pages),
            extract_text: controls.extractText,
            extract_tables: controls.extractTables,
            extract_charts: controls.extractCharts,
            preprocessing: {
              deskew: controls.deskew,
              denoise: controls.denoise,
              contrast_enhance: controls.contrastEnhance,
            },
            advanced,
          },
        };
      setLastRequest(payload);
      setResult(null);
      setEdits({ text: {}, tables: {} });
      setSelection(null);
      setIsExtracting(true);
      extractionController.current?.abort();
      const controller = new AbortController();
      extractionController.current = controller;

      try {
        const created = await client.createExtraction(payload, controller.signal);
        setJob(created);
        appendHistory(created, doc.name);
        const finalJob = await client.pollExtraction(created.jobId, {
          intervalMs: settings.pollIntervalMs,
          signal: controller.signal,
          onUpdate: (update) => {
            setJob(update);
            appendHistory(update, doc.name);
          },
        });
        setJob(finalJob);
        appendHistory(finalJob, doc.name);
        if (finalJob.status === "completed") {
          const extractionResult = await client.getExtractionResult(finalJob.jobId, controller.signal);
          setResult(extractionResult);
          setActiveTab("overview");
          notify({ tone: "success", title: "Extraction complete" });
        } else if (finalJob.status === "cancelled") {
          notify({ tone: "warning", title: "Extraction cancelled" });
        } else {
          notify({
            tone: "error",
            title: "Extraction failed",
            description: finalJob.error ?? "The engine reported a failure.",
          });
        }
      } catch (error) {
        if (error instanceof ApiError && error.isAborted) {
          notify({ tone: "warning", title: "Extraction cancelled" });
        } else {
          const message = error instanceof Error ? error.message : "Extraction failed";
          setJob((prev) =>
            prev
              ? { ...prev, status: "failed", error: message }
              : { jobId: "", documentId: doc.id, status: "failed", progress: 0, stage: null, message: null, error: message, createdAt: null, updatedAt: null, completedAt: null, durationMs: null, warnings: [] },
          );
          notify({ tone: "error", title: "Extraction error", description: message });
        }
      } finally {
        if (extractionController.current === controller) {
          extractionController.current = null;
          setIsExtracting(false);
        }
      }
    },
    [activeDocument, appendHistory, client, controls, notify, settings.pollIntervalMs],
  );

  const cancelExtraction = React.useCallback(async () => {
    const current = job;
    if (!current?.jobId) return;
    try {
      await client.cancelExtraction(current.jobId);
    } catch {
      // Polling abort still stops local tracking.
    }
    extractionController.current?.abort();
    setIsExtracting(false);
    setJob((prev) => (prev ? { ...prev, status: "cancelled" } : prev));
  }, [client, job]);

  const retryExtraction = React.useCallback(async () => {
    if (lastRequest) await startExtraction(lastRequest);
    else await startExtraction();
  }, [lastRequest, startExtraction]);

  const loadJob = React.useCallback(
    async (jobId: string) => {
      try {
        const loaded = await client.getExtraction(jobId);
        setJob(loaded);
        appendHistory(loaded, activeDocument?.record.name ?? "Document");
        if (loaded.status === "completed") {
          const extractionResult = await client.getExtractionResult(jobId);
          setResult(extractionResult);
          setActiveTab("overview");
        } else {
          setResult(null);
        }
        if (!activeDocument || activeDocument.record.id !== loaded.documentId) {
          try {
            const doc = await client.getDocument(loaded.documentId);
            setActiveSession(doc);
          } catch {
            // Show whatever job data the engine returned.
          }
        }
        setView("workspace");
      } catch (error) {
        notify({
          tone: "error",
          title: "Could not load extraction",
          description: error instanceof Error ? error.message : undefined,
        });
      }
    },
    [activeDocument, appendHistory, client, notify, setActiveSession],
  );

  const getCorrectedResult = React.useCallback((): ExtractionResult | null => {
    if (!result) return null;
    return {
      ...result,
      text: result.text.map((t) => ({ ...t, text: edits.text[t.id] ?? t.text })),
      tables: result.tables.map((table) => {
        const corrected = edits.tables[table.id];
        return corrected ? { ...table, rows: corrected } : table;
      }),
    };
  }, [edits, result]);

  const setZoom = React.useCallback((value: number) => {
    setZoomRaw(Math.max(0.25, Math.min(5, value)));
    setZoomMode("manual");
  }, []);

  const setZoomDisplay = React.useCallback<React.Dispatch<React.SetStateAction<number>>>((value) => {
    setZoomRaw((prev) => {
      const next = typeof value === "function" ? value(prev) : value;
      return Math.max(0.25, Math.min(5, next));
    });
  }, []);

  const value: WorkspaceContextValue = {
    client,
    settings,
    updateSettings,
    connection,
    connectionError,
    health,
    capabilities,
    refreshEngine,
    view,
    setView,
    newExtraction,
    activeDocument,
    recentDocuments,
    uploads,
    uploadFiles,
    cancelUpload,
    retryUpload,
    removeUpload,
    selectDocument,
    removeRecentDocument,
    controls,
    setControls,
    lastRequest,
    job,
    isExtracting,
    startExtraction,
    cancelExtraction,
    retryExtraction,
    loadJob,
    result,
    edits,
    setTextEdit: (id, text) => setEdits((prev) => ({ ...prev, text: { ...prev.text, [id]: text } })),
    setTableCell: (tableId, row, col, value) =>
      setEdits((prev) => {
        const base = prev.tables[tableId] ?? [];
        const rows = base.map((r) => [...r]);
        while (rows.length <= row) rows.push([]);
        while ((rows[row]?.length ?? 0) <= col) rows[row]!.push("");
        rows[row]![col] = value;
        return { ...prev, tables: { ...prev.tables, [tableId]: rows } };
      }),
    resetEdits: () => setEdits({ text: {}, tables: {} }),
    getCorrectedResult,
    history,
    clearHistory: () => setHistory([]),
    selection,
    setSelection,
    activeTab,
    setActiveTab,
    showControls,
    setShowControls,
    zoom,
    setZoom,
    setZoomDisplay,
    zoomMode,
    setZoomMode,
    page,
    setPage,
    pageCount,
    setPageCount,
  };

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = React.useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}
