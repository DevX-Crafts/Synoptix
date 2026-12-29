"use client";

import * as React from "react";
import { Download, Server } from "lucide-react";
import type { ExportFormat, ExtractionResult } from "@synoptix/api-client";
import { Button, Checkbox, Dialog, Field, Select } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";
import { useToast } from "@synoptix/ui";

function csvEscape(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
}

function buildCsv(data: ExtractionResult | null): string {
  if (!data) return "";
  const lines: string[] = [];
  for (const table of data.tables) {
    lines.push(`# Table ${table.id} (page ${table.page})`);
    for (const row of table.rows) lines.push(row.map(csvEscape).join(","));
    lines.push("");
  }
  if (data.tables.length === 0 && data.text.length > 0) {
    lines.push("page,text,confidence");
    for (const item of data.text) {
      lines.push([item.page, csvEscape(item.text), item.confidence ?? ""].join(","));
    }
  }
  return lines.join("\n");
}

function buildMarkdown(data: ExtractionResult | null): string {
  if (!data) return "";
  const lines: string[] = [`# Extraction results — ${data.documentId}`, ""];
  if (data.text.length > 0) {
    lines.push("## Text", "");
    for (const item of data.text) lines.push(`- (p.${item.page}) ${item.text.replace(/\n/g, " ")}`);
    lines.push("");
  }
  for (const [index, table] of data.tables.entries()) {
    lines.push(`## Table ${index + 1} (page ${table.page})`, "");
    const columns = Math.max(0, ...table.rows.map((r) => r.length));
    for (let c = 0; c < columns; c += 1) {
      const header = table.colHeaders[c] ?? `Column ${c + 1}`;
      const cells = table.rows.map((r) => csvEscape(r[c] ?? ""));
      lines.push(`| ${csvEscape(header)} | ${cells.join(" | ")} |`);
      if (c === 0) lines.push(`| ${"---".repeat(1)} | ${cells.map(() => "---").join(" | ")} |`);
    }
    lines.push("");
  }
  if (data.charts.length > 0) {
    lines.push("## Charts", "");
    for (const chart of data.charts) {
      lines.push(`- ${chart.title ?? chart.id}: ${chart.chartType ?? "chart"}, ${chart.series.length} series`);
    }
  }
  return lines.join("\n");
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function decodeContent(content: string, encoding: string | undefined): Blob {
  if (encoding?.toLowerCase() === "base64" || /^[A-Za-z0-9+/=\s]+$/.test(content) && content.length % 4 === 0) {
    try {
      const binary = atob(content.replace(/\s/g, ""));
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
      return new Blob([bytes]);
    } catch {
      return new Blob([content]);
    }
  }
  return new Blob([content]);
}

export function ExportDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { result, getCorrectedResult, activeDocument, client, capabilities } = useWorkspace();
  const { notify } = useToast();
  const [format, setFormat] = React.useState<ExportFormat>("json");
  const [includeEvidence, setIncludeEvidence] = React.useState(true);
  const [busy, setBusy] = React.useState(false);

  const advertised = capabilities?.raw.export_formats;
  const formats: ExportFormat[] = Array.isArray(advertised)
    ? (advertised.map((f) => String(f).toLowerCase()).filter((f): f is ExportFormat =>
        ["json", "csv", "xlsx", "markdown"].includes(f),
      ))
    : ["json", "csv", "markdown"];

  const baseName = (activeDocument?.record.name ?? "synoptix").replace(/\.[^.]+$/, "");

  async function exportViaEngine() {
    if (!result) return;
    setBusy(true);
    try {
      const response = await client.createExport({
        job_id: result.jobId || undefined,
        document_id: result.documentId || undefined,
        format,
        include_evidence: includeEvidence,
        data: getCorrectedResult() as unknown as Record<string, unknown>,
      });
      const resolvedFormat = String(response.format ?? response.export_format ?? format).toLowerCase();
      const ext = ["json", "csv", "xlsx", "markdown"].includes(resolvedFormat) ? resolvedFormat : format;
      const filename = response.filename ?? `${baseName}.${ext}`;
      if (typeof response.download_url === "string" && response.download_url) {
        const url = new URL(response.download_url, client.baseUrl).toString();
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
      } else if (typeof response.content === "string") {
        triggerDownload(decodeContent(response.content, response.encoding), filename);
      } else if (response.content !== undefined && response.content !== null) {
        const text = JSON.stringify(response.content, null, 2);
        triggerDownload(new Blob([text], { type: response.mime_type ?? response.content_type ?? "application/json" }), filename);
      } else {
        throw new Error("The engine accepted the export request but returned no file content or download URL.");
      }
      notify({ tone: "success", title: "Export ready", description: filename });
      onClose();
    } catch (error) {
      notify({
        tone: "error",
        title: "Export failed",
        description: error instanceof Error ? error.message : "Engine export failed",
      });
    } finally {
      setBusy(false);
    }
  }

  function exportLocally() {
    const corrected = getCorrectedResult();
    if (!corrected) return;
    let content: string;
    let mime: string;
    if (format === "csv") {
      content = buildCsv(corrected);
      mime = "text/csv;charset=utf-8";
    } else if (format === "markdown") {
      content = buildMarkdown(corrected);
      mime = "text/markdown;charset=utf-8";
    } else {
      content = JSON.stringify(includeEvidence ? corrected : { ...corrected, evidence: [] }, null, 2);
      mime = "application/json;charset=utf-8";
    }
    triggerDownload(new Blob([content], { type: mime }), `${baseName}.${format}`);
    notify({ tone: "success", title: "Exported locally", description: `${baseName}.${format}` });
    onClose();
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Export extraction results"
      description="Exports include your cell and text corrections. Files stay on your device."
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          {format !== "xlsx" && (
            <Button variant="secondary" size="sm" onClick={exportLocally}>
              Download locally
            </Button>
          )}
          <Button
            variant="primary"
            size="sm"
            loading={busy}
            leadingIcon={<Server size={13} />}
            onClick={() => void exportViaEngine()}
          >
            Export with engine
          </Button>
        </>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <Field label="Format" htmlFor="export-format">
          <Select
            id="export-format"
            value={format}
            onChange={(e) => setFormat(e.target.value as ExportFormat)}
          >
            {formats.map((f) => (
              <option key={f} value={f}>
                {f.toUpperCase()}
              </option>
            ))}
          </Select>
        </Field>
        <Checkbox
          label="Include evidence and provenance (JSON)"
          checked={includeEvidence}
          onChange={(e) => setIncludeEvidence(e.target.checked)}
        />
        <div style={{ fontSize: 11.5, color: "var(--syn-text-muted)", lineHeight: 1.55 }}>
          <Download size={12} style={{ verticalAlign: -2, marginRight: 5 }} />
          “Export with engine” calls <code>POST /api/v1/exports</code>. “Download locally” writes the
          corrected result directly from this browser without contacting the engine.
        </div>
      </div>
    </Dialog>
  );
}
