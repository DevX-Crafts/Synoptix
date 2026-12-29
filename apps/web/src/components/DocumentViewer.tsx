"use client";

import * as React from "react";
import { ChevronLeft, ChevronRight, FileWarning, Layers } from "lucide-react";
import type * as PdfJs from "pdfjs-dist";
import { boxToPixels } from "@synoptix/api-client";
import type { BoundingBox, SelectionTarget } from "@synoptix/api-client";
import { Badge, Button, EmptyState, ErrorState, Tooltip } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";
import { UploadPanel } from "./UploadPanel";

type PdfModule = typeof PdfJs;

interface OverlayItem {
  key: string;
  target: SelectionTarget;
  box: BoundingBox;
  label: string;
}

function tabForKind(kind: SelectionTarget["kind"]): string {
  return kind === "text" ? "text" : kind === "table" ? "tables" : kind === "chart" ? "charts" : "evidence";
}

function isPdfFile(file: File | Blob, name: string): boolean {
  return name.toLowerCase().endsWith(".pdf") || file.type === "application/pdf";
}

export function DocumentViewer() {
  const {
    activeDocument,
    capabilities,
    uploadFiles,
    result,
    selection,
    setSelection,
    setActiveTab,
    settings,
    zoom,
    setZoom,
    setZoomDisplay,
    zoomMode,
    page,
    setPage,
    pageCount,
    setPageCount,
  } = useWorkspace();

  const stageRef = React.useRef<HTMLDivElement>(null);
  const canvasRef = React.useRef<HTMLCanvasElement>(null);
  const thumbRefs = React.useRef<Map<number, HTMLCanvasElement>>(new Map());
  const pdfDocRef = React.useRef<PdfJs.PDFDocumentProxy | null>(null);
  const pdfModuleRef = React.useRef<PdfModule | null>(null);

  const [stageSize, setStageSize] = React.useState({ width: 800, height: 600 });
  const [baseSize, setBaseSize] = React.useState({ width: 0, height: 0 });
  const [pdfError, setPdfError] = React.useState<string | null>(null);
  const [draggingFiles, setDraggingFiles] = React.useState(false);
  const [panning, setPanning] = React.useState(false);
  const [pan, setPan] = React.useState({ x: 0, y: 0 });
  const panStart = React.useRef<{ x: number; y: number; panX: number; panY: number } | null>(null);

  const doc = activeDocument?.record;
  const isPdf = Boolean(activeDocument && isPdfFile(activeDocument.localFile ?? new Blob(), doc?.name ?? ""));
  const hasPreview = Boolean(activeDocument?.objectUrl || activeDocument?.record.previewUrl);

  React.useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const observer = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect) setStageSize({ width: rect.width, height: rect.height });
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Load PDF document via pdf.js (real local rendering, no external CDN).
  React.useEffect(() => {
    if (!isPdf || !activeDocument?.objectUrl) return;
    let cancelled = false;
    pdfDocRef.current?.destroy().catch(() => undefined);
    pdfDocRef.current = null;

    (async () => {
      try {
        const pdfjs = await import("pdfjs-dist");
        if (cancelled) return;
        pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";
        pdfModuleRef.current = pdfjs;
        setPdfError(null);
        setPageCount(0);
        const source = activeDocument.localFile
          ? new Uint8Array(await activeDocument.localFile.arrayBuffer())
          : activeDocument.objectUrl!;
        const task = pdfjs.getDocument({ data: typeof source === "string" ? undefined : source, url: typeof source === "string" ? source : undefined });
        const pdf = await task.promise;
        if (cancelled) {
          await pdf.destroy();
          return;
        }
        pdfDocRef.current = pdf;
        setPageCount(pdf.numPages);
        setPage((p) => Math.min(Math.max(1, p), pdf.numPages));
      } catch (error) {
        if (!cancelled) {
          setPdfError(error instanceof Error ? error.message : "Could not render this PDF.");
          setPageCount(0);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [activeDocument, isPdf, setPage, setPageCount]);

  // Compute effective scale for fit modes.
  const effectiveScale = React.useMemo(() => {
    if (!baseSize.width || !baseSize.height) return zoom;
    if (zoomMode === "fit-width") {
      return Math.max(0.25, Math.min(5, (stageSize.width - 48) / baseSize.width));
    }
    if (zoomMode === "fit-page") {
      return Math.max(
        0.25,
        Math.min(5, Math.min((stageSize.width - 48) / baseSize.width, (stageSize.height - 48) / baseSize.height)),
      );
    }
    return zoom;
  }, [baseSize, stageSize, zoom, zoomMode]);

  React.useEffect(() => {
    if (zoomMode !== "manual" && effectiveScale > 0) setZoomDisplay(effectiveScale);
  }, [effectiveScale, zoomMode, setZoomDisplay]);

  // Render current PDF page to canvas.
  React.useEffect(() => {
    if (!isPdf || !pdfDocRef.current || !pdfModuleRef.current || !canvasRef.current) return;
    let cancelled = false;
    let renderTask: { cancel: () => void; promise: Promise<unknown> } | null = null;
    const pdf = pdfDocRef.current;

    (async () => {
      try {
        const pdfPage = await pdf.getPage(page);
        if (cancelled) return;
        const baseViewport = pdfPage.getViewport({ scale: 1 });
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const viewport = pdfPage.getViewport({ scale: effectiveScale * dpr });
        const canvas = canvasRef.current;
        if (!canvas) return;
        canvas.width = Math.max(1, Math.floor(viewport.width));
        canvas.height = Math.max(1, Math.floor(viewport.height));
        canvas.style.width = `${baseViewport.width * effectiveScale}px`;
        canvas.style.height = `${baseViewport.height * effectiveScale}px`;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        renderTask = pdfPage.render({ canvas, canvasContext: ctx, viewport });
        await renderTask.promise;
        if (!cancelled) setBaseSize({ width: baseViewport.width, height: baseViewport.height });
      } catch (error) {
        if (!cancelled && !(error instanceof Error && error.name === "RenderingCancelledException")) {
          setPdfError(error instanceof Error ? error.message : "Could not render PDF page.");
        }
      }
    })();

    return () => {
      cancelled = true;
      renderTask?.cancel();
    };
  }, [page, effectiveScale, isPdf, activeDocument]);

  // Render PDF thumbnails.
  React.useEffect(() => {
    if (!isPdf || !pdfDocRef.current || pageCount <= 1) return;
    let cancelled = false;
    const pdf = pdfDocRef.current;
    (async () => {
      for (let p = 1; p <= Math.min(pageCount, 40); p += 1) {
        if (cancelled) return;
        const canvas = thumbRefs.current.get(p);
        if (!canvas) continue;
        try {
          const pdfPage = await pdf.getPage(p);
          const viewport = pdfPage.getViewport({ scale: 0.14 });
          canvas.width = Math.floor(viewport.width);
          canvas.height = Math.floor(viewport.height);
          const ctx = canvas.getContext("2d");
          if (ctx) await pdfPage.render({ canvas, canvasContext: ctx, viewport }).promise;
        } catch {
          // Thumbnail failures are non-blocking; main page reporting handles errors.
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [isPdf, pageCount, activeDocument]);

  const renderedWidth = baseSize.width * effectiveScale;
  const renderedHeight = baseSize.height * effectiveScale;

  // Build bounding box overlays for the current page from actual engine results.
  const overlays = React.useMemo<OverlayItem[]>(() => {
    if (!result || !settings.showOverlays || !renderedWidth || !renderedHeight) return [];
    const items: OverlayItem[] = [];
    for (const text of result.text) {
      if (text.page !== page || !text.bbox) continue;
      items.push({
        key: `text-${text.id}`,
        target: { kind: "text", id: text.id, page, bbox: text.bbox },
        box: text.bbox,
        label: `Text: ${text.text.slice(0, 48)}`,
      });
    }
    for (const table of result.tables) {
      if (table.page !== page || !table.bbox) continue;
      items.push({
        key: `table-${table.id}`,
        target: { kind: "table", id: table.id, page, bbox: table.bbox },
        box: table.bbox,
        label: `Table (${table.rows.length} rows)`,
      });
    }
    for (const chart of result.charts) {
      if (chart.page !== page || !chart.bbox) continue;
      items.push({
        key: `chart-${chart.id}`,
        target: { kind: "chart", id: chart.id, page, bbox: chart.bbox },
        box: chart.bbox,
        label: `Chart: ${chart.chartType ?? "Detected"}`,
      });
    }
    for (const evidence of result.evidence) {
      if (evidence.page !== page || !evidence.bbox) continue;
      items.push({
        key: `evidence-${evidence.id}`,
        target: { kind: "evidence", id: evidence.id, page, bbox: evidence.bbox },
        box: evidence.bbox,
        label: `Evidence: ${evidence.method ?? "Source region"}`,
      });
    }
    return items;
  }, [result, settings.showOverlays, renderedWidth, renderedHeight, page]);

  if (!activeDocument) {
    return (
      <div className="syn-scroll" style={{ flex: 1, overflowY: "auto" }}>
        <div style={{ minHeight: "100%", display: "flex", alignItems: "center" }}>
          <UploadPanel />
        </div>
      </div>
    );
  }

  if (!hasPreview) {
    return (
      <div style={{ flex: 1, display: "grid", placeItems: "center", padding: 24 }}>
        <EmptyState
          icon={<FileWarning size={18} />}
          title="Preview unavailable"
          description="This document was opened from history and the local engine did not provide a preview URL. Open the original file to view it."
        />
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flex: 1, minHeight: 0, minWidth: 0 }}>
      {pageCount > 1 && (
        <div
          className="syn-scroll"
          style={{
            width: 76,
            flexShrink: 0,
            background: "var(--syn-bg-subtle)",
            borderRight: "1px solid var(--syn-border)",
            padding: "10px 8px",
            overflowY: "auto",
            display: "flex",
            flexDirection: "column",
            gap: 8,
            alignItems: "center",
          }}
          aria-label="Page thumbnails"
        >
          {Array.from({ length: Math.min(pageCount, 40) }, (_, i) => i + 1).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPage(p)}
              aria-label={`Go to page ${p}`}
              aria-current={page === p ? "page" : undefined}
              style={{
                padding: 2,
                borderRadius: "var(--syn-radius-sm)",
                border: page === p ? "2px solid var(--syn-accent)" : "1px solid var(--syn-border)",
                background: "#fff",
                cursor: "pointer",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 2,
              }}
            >
              <canvas
                ref={(el) => {
                  if (el) thumbRefs.current.set(p, el);
                  else thumbRefs.current.delete(p);
                }}
                style={{ display: "block", maxWidth: 54, height: "auto" }}
              />
              <span style={{ fontSize: 10, color: "var(--syn-text-muted)" }}>{p}</span>
            </button>
          ))}
        </div>
      )}

      <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
        <div
          ref={stageRef}
          className="syn-viewer-stage syn-scroll"
          data-panning={panning}
          onDragOver={(event) => {
            event.preventDefault();
            setDraggingFiles(true);
          }}
          onDragLeave={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDraggingFiles(false);
          }}
          onDrop={(event) => {
            event.preventDefault();
            setDraggingFiles(false);
            if (event.dataTransfer.files.length > 0) void uploadFiles(Array.from(event.dataTransfer.files));
          }}
          onPointerDown={(event) => {
            if (event.button !== 0 || (event.target as HTMLElement).closest(".syn-bbox")) return;
            panStart.current = { x: event.clientX, y: event.clientY, panX: pan.x, panY: pan.y };
            setPanning(true);
            event.currentTarget.setPointerCapture(event.pointerId);
          }}
          onPointerMove={(event) => {
            if (!panStart.current) return;
            setPan({
              x: panStart.current.panX + event.clientX - panStart.current.x,
              y: panStart.current.panY + event.clientY - panStart.current.y,
            });
          }}
          onPointerUp={() => {
            panStart.current = null;
            setPanning(false);
          }}
          onPointerCancel={() => {
            panStart.current = null;
            setPanning(false);
          }}
          onWheel={(event) => {
            if (event.ctrlKey || event.metaKey) {
              event.preventDefault();
              setZoom(effectiveScale + (event.deltaY < 0 ? 0.15 : -0.15));
            }
          }}
          style={{ outline: draggingFiles ? "2px dashed var(--syn-accent)" : undefined, outlineOffset: -4 }}
        >
          {draggingFiles && (
            <div
              style={{
                position: "absolute",
                inset: 12,
                zIndex: 20,
                display: "grid",
                placeItems: "center",
                background: "var(--syn-accent-subtle)",
                border: "2px dashed var(--syn-accent)",
                borderRadius: "var(--syn-radius-lg)",
                fontSize: 14,
                fontWeight: 600,
                color: "var(--syn-accent-text)",
                pointerEvents: "none",
              }}
            >
              Drop files to upload
            </div>
          )}

          {pdfError ? (
            <ErrorState title="PDF rendering failed" description={pdfError} />
          ) : loadingDoc ? (
            <div style={{ fontSize: 12.5, color: "var(--syn-text-muted)" }}>Rendering PDF…</div>
          ) : (
            <div
              className="syn-page-surface"
              style={{
                width: renderedWidth || undefined,
                height: renderedHeight || undefined,
                transform: `translate(${pan.x}px, ${pan.y}px)`,
                minWidth: renderedWidth ? undefined : 200,
                minHeight: renderedHeight ? undefined : 260,
              }}
            >
              {isPdf ? (
                <canvas ref={canvasRef} style={{ display: "block" }} />
              ) : (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={activeDocument.objectUrl ?? activeDocument.record.previewUrl ?? ""}
                  alt={doc?.name ?? "Document preview"}
                  draggable={false}
                  onLoad={(event) => {
                    const img = event.currentTarget;
                    if (img.naturalWidth > 0) {
                      setBaseSize({ width: img.naturalWidth, height: img.naturalHeight });
                      setPageCount(1);
                    }
                  }}
                  onError={() => setPdfError("The document preview could not be loaded.")}
                  style={{ display: "block", width: renderedWidth || "100%", height: "auto" }}
                />
              )}

              {overlays.map((item) => {
                const rect = boxToPixels(
                  item.box,
                  renderedWidth,
                  renderedHeight,
                  result?.coordinateSpace ?? "normalized",
                  result?.pageWidth ?? baseSize.width,
                  result?.pageHeight ?? baseSize.height,
                );
                const selected =
                  selection?.id === item.target.id && selection?.kind === item.target.kind;
                return (
                  <Tooltip key={item.key} text={item.label}>
                    <div
                      className={`syn-bbox syn-bbox--${item.target.kind}`}
                      data-selected={selected}
                      role="button"
                      tabIndex={0}
                      aria-label={item.label}
                      style={{
                        left: rect.left,
                        top: rect.top,
                        width: rect.width,
                        height: rect.height,
                      }}
                      onClick={(event) => {
                        event.stopPropagation();
                        setSelection(item.target);
                        setActiveTab(tabForKind(item.target.kind));
                      }}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          setSelection(item.target);
                          setActiveTab(tabForKind(item.target.kind));
                        }
                      }}
                    />
                  </Tooltip>
                );
              })}
            </div>
          )}
        </div>

        <div
          style={{
            height: 36,
            flexShrink: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            padding: "0 12px",
            background: "var(--syn-bg-subtle)",
            borderTop: "1px solid var(--syn-border)",
            fontSize: 11.5,
            color: "var(--syn-text-muted)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Previous page"
              disabled={page <= 1}
              onClick={() => {
                setPage(page - 1);
                setPan({ x: 0, y: 0 });
              }}
            >
              <ChevronLeft size={14} />
            </Button>
            <span className="syn-mono">
              {page} / {Math.max(1, pageCount)}
            </span>
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Next page"
              disabled={page >= Math.max(1, pageCount)}
              onClick={() => {
                setPage(page + 1);
                setPan({ x: 0, y: 0 });
              }}
            >
              <ChevronRight size={14} />
            </Button>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Badge tone="neutral">
              <Layers size={11} /> {overlays.length} overlays
            </Badge>
            {pan.x !== 0 || pan.y !== 0 ? (
              <Button variant="ghost" size="sm" onClick={() => setPan({ x: 0, y: 0 })}>
                Reset pan
              </Button>
            ) : null}
            {capabilities?.formats.length ? (
              <span style={{ fontSize: 10.5 }}>Drag to pan · Ctrl+scroll to zoom</span>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
