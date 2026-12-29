"use client";

import * as React from "react";
import {
  AlertTriangle,
  BarChart3,
  Check,
  ChevronDown,
  ChevronRight,
  Clipboard,
  Copy,
  Download,
  FileJson,
  Search,
  ShieldCheck,
  Table2,
} from "lucide-react";
import { formatBytes, formatDuration } from "@synoptix/api-client";
import type { BoundingBox, SelectionTarget } from "@synoptix/api-client";
import { Badge, Button, EmptyState, Input, TabPanel, Tabs, Tooltip } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";
import { ExtractionControlsPanel } from "./ExtractionControlsPanel";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "text", label: "Text" },
  { id: "tables", label: "Tables" },
  { id: "charts", label: "Charts" },
  { id: "json", label: "JSON" },
  { id: "evidence", label: "Evidence" },
] as const;

function confidenceBadge(value: number | null) {
  if (value === null) return <Badge tone="neutral">—</Badge>;
  const tone = value >= 85 ? "success" : value >= 60 ? "warning" : "danger";
  return <Badge tone={tone}>{Math.round(value)}%</Badge>;
}

function bboxLabel(box: BoundingBox | null): string {
  if (!box) return "—";
  return `[${box.x.toFixed(3)}, ${box.y.toFixed(3)}, ${box.width.toFixed(3)}, ${box.height.toFixed(3)}]`;
}

function downloadBlob(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copyText(value: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(value);
    return true;
  } catch {
    return false;
  }
}

export function ResultPanel({ onExport }: { onExport: () => void }) {
  const {
    result,
    getCorrectedResult,
    edits,
    setTextEdit,
    setTableCell,
    activeDocument,
    job,
    selection,
    setSelection,
    activeTab,
    setActiveTab,
    page,
    setPage,
    showControls,
    setShowControls,
    isExtracting,
    startExtraction,
  } = useWorkspace();

  const [textSearch, setTextSearch] = React.useState("");
  const [selectedTableId, setSelectedTableId] = React.useState<string | null>(null);
  const [selectedCell, setSelectedCell] = React.useState<{ row: number; col: number } | null>(null);
  const [copied, setCopied] = React.useState<string | null>(null);
  const [collapsedKeys, setCollapsedKeys] = React.useState<Record<string, boolean>>({});

  // Locate the source page when an extracted element is selected.
  React.useEffect(() => {
    if (selection && selection.page !== page) setPage(selection.page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selection?.id, selection?.kind, selection?.page]);

  const corrected = getCorrectedResult();
  const counts = {
    text: result?.text.length ?? 0,
    tables: result?.tables.length ?? 0,
    charts: result?.charts.length ?? 0,
    evidence: result?.evidence.length ?? 0,
  };

  function select(target: SelectionTarget) {
    setSelection(target);
  }

  function isSelected(kind: SelectionTarget["kind"], id: string): boolean {
    return selection?.kind === kind && selection?.id === id;
  }

  async function markCopied(key: string, value: string) {
    if (await copyText(value)) {
      setCopied(key);
      setTimeout(() => setCopied(null), 1500);
    }
  }

  const currentTable =
    result?.tables.find((t) => t.id === selectedTableId) ?? result?.tables[0] ?? null;
  const tableRows = currentTable ? (edits.tables[currentTable.id] ?? currentTable.rows) : [];

  const jsonPayload = React.useMemo(() => {
    if (!corrected) return null;
    return {
      job_id: corrected.jobId,
      document_id: corrected.documentId,
      coordinate_space: corrected.coordinateSpace,
      duration_ms: corrected.durationMs,
      warnings: corrected.warnings,
      metadata: corrected.metadata,
      text: corrected.text,
      tables: corrected.tables.map((t) => ({ ...t, rows: edits.tables[t.id] ?? t.rows })),
      charts: corrected.charts,
      evidence: corrected.evidence,
    };
  }, [corrected, edits.tables]);

  const jsonText = jsonPayload ? JSON.stringify(jsonPayload, null, 2) : "";

  return (
    <div style={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0, minWidth: 0 }}>
      <Tabs
        items={TABS.map((t) => ({
          id: t.id,
          label: t.label,
          count:
            t.id === "overview"
              ? undefined
              : counts[t.id as keyof typeof counts],
        }))}
        value={activeTab}
        onChange={setActiveTab}
        ariaLabel="Extraction result sections"
      />

      {!result && showControls && (
        <div style={{ borderBottom: "1px solid var(--syn-border)" }}>
          <ExtractionControlsPanel onClose={() => setShowControls(false)} />
        </div>
      )}

      <div className="syn-scroll" style={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
        {!result ? (
          <TabPanel id={activeTab}>
            <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 14 }}>
              {!showControls && (
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 12.5, fontWeight: 600 }}>Extraction options</span>
                  <Button variant="ghost" size="sm" onClick={() => setShowControls(true)}>
                    Configure
                  </Button>
                </div>
              )}
              {activeDocument ? (
                <EmptyState
                  icon={<FileJson size={18} />}
                  title={job?.status === "failed" ? "Extraction failed" : "No results yet"}
                  description={
                    job?.error ??
                    (job?.status === "running" || job?.status === "queued"
                      ? `Engine is ${job.stage ?? job.status}…`
                      : "Run an extraction on the open document to see real results from the local engine.")
                  }
                  action={
                    !isExtracting ? (
                      <Button
                        variant="primary"
                        size="sm"
                        leadingIcon={<Check size={14} />}
                        onClick={() => void startExtraction()}
                      >
                        Start extraction
                      </Button>
                    ) : undefined
                  }
                />
              ) : (
                <EmptyState
                  title="No document selected"
                  description="Upload an image or PDF to begin extraction."
                />
              )}
            </div>
          </TabPanel>
        ) : (
          <>
            {activeTab === "overview" && (
              <TabPanel id="overview" style={{ padding: 16, display: "flex", flexDirection: "column", gap: 16 }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                  <div style={{ fontSize: 12.5, fontWeight: 650 }}>Document overview</div>
                  <Badge tone={job?.status === "failed" ? "danger" : "success"}>
                    {job?.status ?? "completed"}
                  </Badge>
                </div>
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
                    gap: 8,
                  }}
                >
                  {[
                    ["Document", activeDocument?.record.name ?? result.documentId],
                    ["Size", formatBytes(activeDocument?.record.sizeBytes)],
                    ["Pages", String(result.pages.length || activeDocument?.record.pageCount || 1)],
                    ["Elements", String(counts.text + counts.tables + counts.charts)],
                    ["Tables", String(counts.tables)],
                    ["Charts", String(counts.charts)],
                    ["Processing time", formatDuration(result.durationMs ?? job?.durationMs)],
                    ["Coordinate space", result.coordinateSpace],
                  ].map(([label, value]) => (
                    <div
                      key={label}
                      style={{
                        padding: "10px 11px",
                        background: "var(--syn-bg-subtle)",
                        border: "1px solid var(--syn-border)",
                        borderRadius: "var(--syn-radius-md)",
                        minWidth: 0,
                      }}
                    >
                      <div style={{ fontSize: 10.5, color: "var(--syn-text-faint)", marginBottom: 4 }}>
                        {label}
                      </div>
                      <div
                        style={{ fontSize: 12.5, fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                        title={value}
                      >
                        {value}
                      </div>
                    </div>
                  ))}
                </div>

                {result.warnings.length > 0 && (
                  <div
                    role="status"
                    style={{
                      padding: 11,
                      border: "1px solid var(--syn-warning-border)",
                      background: "var(--syn-warning-subtle)",
                      borderRadius: "var(--syn-radius-md)",
                      fontSize: 12,
                      color: "var(--syn-warning)",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 650, marginBottom: 5 }}>
                      <AlertTriangle size={14} /> {result.warnings.length} warning(s)
                    </div>
                    <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.55 }}>
                      {result.warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {result.errors.length > 0 && (
                  <div
                    role="alert"
                    style={{
                      padding: 11,
                      border: "1px solid var(--syn-danger-border)",
                      background: "var(--syn-danger-subtle)",
                      borderRadius: "var(--syn-radius-md)",
                      fontSize: 12,
                      color: "var(--syn-danger)",
                    }}
                  >
                    <div style={{ fontWeight: 650, marginBottom: 5 }}>Engine reported errors</div>
                    <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.55 }}>
                      {result.errors.map((e, i) => <li key={i}>{e}</li>)}
                    </ul>
                  </div>
                )}

                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <Button variant="secondary" size="sm" onClick={onExport} leadingIcon={<Download size={14} />}>
                    Export corrected data
                  </Button>
                  {showControls && (
                    <Button variant="ghost" size="sm" onClick={() => setShowControls(false)}>
                      Hide extraction controls
                    </Button>
                  )}
                </div>
              </TabPanel>
            )}

            {activeTab === "text" && (
              <TabPanel id="text" style={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
                <div style={{ padding: "10px 14px", borderBottom: "1px solid var(--syn-border)", display: "flex", gap: 8, alignItems: "center" }}>
                  <div style={{ position: "relative", flex: 1 }}>
                    <Search size={13} style={{ position: "absolute", left: 9, top: 10, color: "var(--syn-text-faint)" }} />
                    <Input
                      aria-label="Search extracted text"
                      placeholder="Search text…"
                      value={textSearch}
                      onChange={(e) => setTextSearch(e.target.value)}
                      style={{ paddingLeft: 28, height: 32 }}
                    />
                  </div>
                  <Tooltip text="Copy all visible text">
                    <Button
                      variant="ghost"
                      size="sm"
                      iconOnly
                      aria-label="Copy all visible text"
                      disabled={result.text.length === 0}
                      onClick={() =>
                        void markCopied(
                          "all-text",
                          result.text
                            .filter((t) => (edits.text[t.id] ?? t.text).toLowerCase().includes(textSearch.toLowerCase()))
                            .map((t) => edits.text[t.id] ?? t.text)
                            .join("\n"),
                        )
                      }
                    >
                      {copied === "all-text" ? <Check size={14} /> : <Clipboard size={14} />}
                    </Button>
                  </Tooltip>
                </div>
                {result.text.length === 0 ? (
                  <EmptyState title="No text elements" description="The engine did not return recognized text for this document." />
                ) : (
                  <div style={{ display: "flex", flexDirection: "column" }}>
                    {result.text
                      .filter((t) => (edits.text[t.id] ?? t.text).toLowerCase().includes(textSearch.toLowerCase()))
                      .map((item) => {
                        const active = isSelected("text", item.id);
                        return (
                          <div
                            key={item.id}
                            onClick={() => item.bbox && select({ kind: "text", id: item.id, page: item.page, bbox: item.bbox })}
                            style={{
                              padding: "11px 14px",
                              borderBottom: "1px solid var(--syn-border-subtle)",
                              background: active ? "var(--syn-accent-subtle)" : "transparent",
                              borderLeft: active ? "2px solid var(--syn-accent)" : "2px solid transparent",
                              cursor: item.bbox ? "pointer" : "default",
                            }}
                          >
                            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 6 }}>
                              <span style={{ fontSize: 10.5, color: "var(--syn-text-faint)" }} className="syn-mono">
                                Page {item.page}{item.method ? ` · ${item.method}` : ""}
                              </span>
                              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                                {confidenceBadge(item.confidence)}
                                <Tooltip text="Copy text">
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    iconOnly
                                    aria-label={`Copy text ${item.id}`}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      void markCopied(item.id, edits.text[item.id] ?? item.text);
                                    }}
                                  >
                                    {copied === item.id ? <Check size={13} /> : <Copy size={13} />}
                                  </Button>
                                </Tooltip>
                              </div>
                            </div>
                            <textarea
                              aria-label={`Edit text element ${item.id}`}
                              value={edits.text[item.id] ?? item.text}
                              onChange={(e) => setTextEdit(item.id, e.target.value)}
                              rows={Math.min(5, Math.max(1, (edits.text[item.id] ?? item.text).split("\n").length))}
                              onFocus={() => item.bbox && select({ kind: "text", id: item.id, page: item.page, bbox: item.bbox })}
                              onClick={(e) => {
                                e.stopPropagation();
                                if (item.bbox) select({ kind: "text", id: item.id, page: item.page, bbox: item.bbox });
                              }}
                              style={{
                                width: "100%",
                                border: "1px solid transparent",
                                borderRadius: "var(--syn-radius-sm)",
                                background: "transparent",
                                color: "var(--syn-text)",
                                fontFamily: "var(--font-sans)",
                                fontSize: 12.5,
                                lineHeight: 1.55,
                                padding: "3px 4px",
                                resize: "vertical",
                              }}
                            />
                          </div>
                        );
                      })}
                  </div>
                )}
              </TabPanel>
            )}

            {activeTab === "tables" && (
              <TabPanel id="tables" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 12 }}>
                {result.tables.length === 0 ? (
                  <EmptyState icon={<Table2 size={18} />} title="No tables detected" description="The engine did not return table structures for this document." />
                ) : (
                  <>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
                      {result.tables.map((table, index) => (
                        <Button
                          key={table.id}
                          variant={currentTable?.id === table.id ? "subtle" : "ghost"}
                          size="sm"
                          onClick={() => {
                            setSelectedTableId(table.id);
                            setSelectedCell(null);
                            if (table.bbox) select({ kind: "table", id: table.id, page: table.page, bbox: table.bbox });
                          }}
                        >
                          Table {index + 1} · p{table.page}
                        </Button>
                      ))}
                      {currentTable && (
                        <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
                          {confidenceBadge(currentTable.confidence)}
                          <Tooltip text="Copy selected cell or entire table as TSV">
                            <Button
                              variant="ghost"
                              size="sm"
                              iconOnly
                              aria-label="Copy table"
                              onClick={() =>
                                void markCopied(
                                  "table",
                                  selectedCell
                                    ? (tableRows[selectedCell.row]?.[selectedCell.col] ?? "")
                                    : tableRows.map((r) => r.join("\t")).join("\n"),
                                )
                              }
                            >
                              {copied === "table" ? <Check size={14} /> : <Copy size={14} />}
                            </Button>
                          </Tooltip>
                        </div>
                      )}
                    </div>
                    {currentTable && (
                      <div className="syn-scroll" style={{ overflow: "auto", border: "1px solid var(--syn-border)", borderRadius: "var(--syn-radius-md)" }}>
                        <table className="syn-grid-table">
                          <thead>
                            <tr>
                              <th style={{ width: 34, textAlign: "center" }}>#</th>
                              {(currentTable.colHeaders.length > 0
                                ? currentTable.colHeaders
                                : Array.from({ length: Math.max(0, ...tableRows.map((r) => r.length)) }, (_, i) => `Col ${i + 1}`)
                              ).map((header, col) => (
                                <th key={col} scope="col">{header}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {tableRows.map((row, rowIndex) => (
                              <tr key={rowIndex}>
                                <th scope="row" style={{ width: 34, textAlign: "center", fontSize: 11 }}>
                                  {currentTable.rowHeaders[rowIndex] ?? rowIndex + 1}
                                </th>
                                {Array.from({ length: Math.max(row.length, currentTable.colHeaders.length || 0) }, (_, col) => {
                                  const selected =
                                    selectedCell?.row === rowIndex && selectedCell?.col === col;
                                  return (
                                    <td
                                      key={col}
                                      data-selected={selected}
                                      onClick={() => {
                                        setSelectedCell({ row: rowIndex, col });
                                        const cell = currentTable.cells.find((c) => c.row === rowIndex && c.col === col);
                                        if (cell?.bbox) {
                                          select({ kind: "table", id: currentTable.id, page: currentTable.page, bbox: cell.bbox });
                                        } else if (currentTable.bbox) {
                                          select({ kind: "table", id: currentTable.id, page: currentTable.page, bbox: currentTable.bbox });
                                        }
                                      }}
                                    >
                                      <input
                                        aria-label={`Row ${rowIndex + 1} column ${col + 1}`}
                                        value={row[col] ?? ""}
                                        onFocus={() => {
                                          setSelectedCell({ row: rowIndex, col });
                                          const cell = currentTable.cells.find((c) => c.row === rowIndex && c.col === col);
                                          if (cell?.bbox) {
                                            select({ kind: "table", id: currentTable.id, page: currentTable.page, bbox: cell.bbox });
                                          } else if (currentTable.bbox) {
                                            select({ kind: "table", id: currentTable.id, page: currentTable.page, bbox: currentTable.bbox });
                                          }
                                        }}
                                        onChange={(e) => setTableCell(currentTable.id, rowIndex, col, e.target.value)}
                                      />
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    <p style={{ fontSize: 11, color: "var(--syn-text-faint)", margin: 0 }}>
                      Edit cells to correct extracted data. Corrections are included in the JSON view and exports.
                    </p>
                  </>
                )}
              </TabPanel>
            )}

            {activeTab === "charts" && (
              <TabPanel id="charts" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 12 }}>
                {result.charts.length === 0 ? (
                  <EmptyState icon={<BarChart3 size={18} />} title="No charts detected" description="The engine did not return chart data for this document." />
                ) : (
                  result.charts.map((chart) => (
                    <div
                      key={chart.id}
                      className="syn-panel"
                      style={{ padding: 12, cursor: chart.bbox ? "pointer" : "default", borderColor: isSelected("chart", chart.id) ? "var(--syn-accent)" : undefined }}
                      onClick={() => chart.bbox && select({ kind: "chart", id: chart.id, page: chart.page, bbox: chart.bbox })}
                    >
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 10 }}>
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontSize: 12.5, fontWeight: 650 }}>
                            {chart.title ?? `Chart · page ${chart.page}`}
                          </div>
                          <div style={{ fontSize: 11, color: "var(--syn-text-muted)" }}>
                            {chart.chartType ?? "Type unspecified"} · {chart.series.length} series
                          </div>
                        </div>
                        {confidenceBadge(chart.confidence)}
                      </div>
                      {chart.labels.length > 0 && (
                        <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 10 }}>
                          {chart.labels.map((label, i) => (
                            <Badge key={i} tone="neutral">{label}</Badge>
                          ))}
                        </div>
                      )}
                      {chart.series.length > 0 ? (
                        <div className="syn-scroll" style={{ overflowX: "auto" }}>
                          <table className="syn-grid-table">
                            <thead>
                              <tr>
                                <th>Series</th>
                                {chart.labels.length > 0
                                  ? chart.labels.map((label, i) => <th key={i}>{label}</th>)
                                  : Array.from({ length: Math.max(0, ...chart.series.map((s) => s.values.length)) }, (_, i) => <th key={i}>{i + 1}</th>)}
                              </tr>
                            </thead>
                            <tbody>
                              {chart.series.map((series, si) => (
                                <tr key={si}>
                                  <th style={{ padding: "0 8px", whiteSpace: "nowrap" }}>{series.name}</th>
                                  {series.values.map((value, vi) => {
                                    const estimated = series.estimated[vi] ?? false;
                                    return (
                                      <td key={vi} style={{ padding: "0 8px", whiteSpace: "nowrap" }}>
                                        {value === null ? "—" : value}
                                        {estimated && (
                                          <span title="Estimated value" style={{ marginLeft: 4, color: "var(--syn-warning)", fontSize: 10 }}>
                                            ~
                                          </span>
                                        )}
                                      </td>
                                    );
                                  })}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : (
                        <div style={{ fontSize: 11.5, color: "var(--syn-text-muted)" }}>No numeric series returned.</div>
                      )}
                      {chart.series.some((s) => s.estimated.some(Boolean)) && (
                        <div style={{ fontSize: 10.5, color: "var(--syn-warning)", marginTop: 8 }}>
                          ~ marks reconstructed / estimated values.
                        </div>
                      )}
                    </div>
                  ))
                )}
              </TabPanel>
            )}

            {activeTab === "json" && (
              <TabPanel id="json" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Badge tone="accent"><FileJson size={11} /> Corrected result</Badge>
                  <div style={{ flex: 1 }} />
                  <Button
                    variant="ghost"
                    size="sm"
                    leadingIcon={copied === "json" ? <Check size={13} /> : <Copy size={13} />}
                    onClick={() => void markCopied("json", jsonText)}
                  >
                    Copy
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    leadingIcon={<Download size={13} />}
                    onClick={() =>
                      downloadBlob(jsonText, `${(activeDocument?.record.name ?? "synoptix").replace(/\.[^.]+$/, "")}.json`, "application/json")
                    }
                  >
                    Download
                  </Button>
                </div>
                {jsonPayload &&
                  Object.entries(jsonPayload).map(([key, value]) => {
                    const collapsed = collapsedKeys[key] ?? false;
                    const isArray = Array.isArray(value);
                    const summary = isArray
                      ? `${(value as unknown[]).length} item(s)`
                      : typeof value === "object" && value !== null
                        ? "object"
                        : String(value ?? "null");
                    return (
                      <div key={key} style={{ border: "1px solid var(--syn-border)", borderRadius: "var(--syn-radius-md)", overflow: "hidden" }}>
                        <button
                          type="button"
                          aria-expanded={!collapsed}
                          onClick={() => setCollapsedKeys((prev) => ({ ...prev, [key]: !prev[key] }))}
                          style={{
                            width: "100%",
                            display: "flex",
                            alignItems: "center",
                            gap: 7,
                            padding: "8px 10px",
                            border: "none",
                            background: "var(--syn-bg-subtle)",
                            color: "var(--syn-text)",
                            cursor: "pointer",
                            fontSize: 12,
                            textAlign: "left",
                          }}
                        >
                          {collapsed ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
                          <span className="syn-mono" style={{ fontWeight: 600 }}>{key}</span>
                          <span style={{ marginLeft: "auto", fontSize: 11, color: "var(--syn-text-faint)" }}>{summary}</span>
                        </button>
                        {!collapsed && (
                          <pre
                            className="syn-scroll syn-mono"
                            style={{
                              margin: 0,
                              padding: 10,
                              fontSize: 11,
                              lineHeight: 1.55,
                              overflowX: "auto",
                              maxHeight: 320,
                              color: "var(--syn-text-secondary)",
                            }}
                          >
                            {JSON.stringify(value, null, 2)}
                          </pre>
                        )}
                      </div>
                    );
                  })}
              </TabPanel>
            )}

            {activeTab === "evidence" && (
              <TabPanel id="evidence" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 12, color: "var(--syn-text-muted)" }}>
                  <ShieldCheck size={14} /> Provenance for every extracted element
                </div>
                {result.evidence.length === 0 ? (
                  <EmptyState title="No evidence records" description="The engine did not return provenance entries for this extraction." />
                ) : (
                  <div className="syn-scroll" style={{ overflow: "auto", border: "1px solid var(--syn-border)", borderRadius: "var(--syn-radius-md)" }}>
                    <table className="syn-grid-table">
                      <thead>
                        <tr>
                          <th>Page</th>
                          <th>Type</th>
                          <th>Bounding box</th>
                          <th>Method</th>
                          <th>Confidence</th>
                          <th>Provenance</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.evidence.map((ev) => (
                          <tr
                            key={ev.id}
                            onClick={() => ev.bbox && select({ kind: "evidence", id: ev.id, page: ev.page, bbox: ev.bbox })}
                            style={{
                              cursor: ev.bbox ? "pointer" : "default",
                              background: isSelected("evidence", ev.id) ? "var(--syn-accent-subtle)" : undefined,
                            }}
                          >
                            <td style={{ padding: "0 8px" }}>{ev.page}</td>
                            <td style={{ padding: "0 8px" }}>{ev.elementType ?? "—"}</td>
                            <td style={{ padding: "0 8px" }} className="syn-mono">{bboxLabel(ev.bbox)}</td>
                            <td style={{ padding: "0 8px" }}>{ev.method ?? "—"}</td>
                            <td style={{ padding: "0 8px" }}>{confidenceBadge(ev.confidence)}</td>
                            <td style={{ padding: "0 8px" }}>{ev.provenance ?? "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {result.evidence.some((e) => e.warnings.length > 0) && (
                  <ul style={{ fontSize: 11.5, color: "var(--syn-warning)", lineHeight: 1.6, paddingLeft: 18 }}>
                    {result.evidence.flatMap((e) => e.warnings.map((w, i) => <li key={`${e.id}-${i}`}>{e.id}: {w}</li>))}
                  </ul>
                )}
              </TabPanel>
            )}
          </>
        )}
      </div>
    </div>
  );
}
