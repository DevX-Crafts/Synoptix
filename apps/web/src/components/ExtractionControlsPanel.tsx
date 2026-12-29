"use client";

import * as React from "react";
import { Play, RotateCcw, Square, X } from "lucide-react";
import { Badge, Button, Checkbox, Field, Input, ProgressBar, Select, Textarea } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";

function matchesFeature(capabilities: ReturnType<typeof useWorkspace>["capabilities"], keys: string[]): boolean {
  if (!capabilities) return false;
  const flags = capabilities.features;
  const entries = Object.entries(flags);
  if (entries.length > 0) {
    return entries.some(([key, enabled]) => enabled && keys.includes(key.toLowerCase()));
  }
  const types = capabilities.extractionTypes.map((t) => t.toLowerCase());
  return keys.some((k) => types.includes(k)) || types.includes("auto") || types.includes("full");
}

export function ExtractionControlsPanel({ onClose }: { onClose?: () => void }) {
  const {
    activeDocument,
    capabilities,
    controls,
    setControls,
    job,
    isExtracting,
    startExtraction,
    cancelExtraction,
    retryExtraction,
    updateSettings,
    settings,
    connection,
  } = useWorkspace();
  const [advancedError, setAdvancedError] = React.useState<string | null>(null);

  const extractionTypes = capabilities?.extractionTypes.length
    ? capabilities.extractionTypes
    : ["auto"];
  const languages = capabilities?.ocrLanguages ?? [];
  const supportsText = matchesFeature(capabilities, ["text", "extract_text", "text_extraction", "ocr"]);
  const supportsTables = matchesFeature(capabilities, ["tables", "table", "extract_tables", "table_extraction"]);
  const supportsCharts = matchesFeature(capabilities, ["charts", "chart", "extract_charts", "chart_extraction"]);
  const supportsDeskew = Boolean(capabilities?.features.deskew || capabilities?.features.preprocessing_deskew);
  const supportsDenoise = Boolean(capabilities?.features.denoise || capabilities?.features.preprocessing_denoise);
  const supportsContrast = Boolean(
    capabilities?.features.contrast_enhance || capabilities?.features.contrast,
  );
  const hasPreprocessing = supportsDeskew || supportsDenoise || supportsContrast;

  function validate(): boolean {
    const raw = controls.advancedJson.trim();
    if (!raw) {
      setAdvancedError(null);
      return true;
    }
    try {
      const parsed: unknown = JSON.parse(raw);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        setAdvancedError("Advanced settings must be a JSON object.");
        return false;
      }
      setAdvancedError(null);
      return true;
    } catch {
      setAdvancedError("Invalid JSON in advanced settings.");
      return false;
    }
  }

  return (
    <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 14 }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ fontSize: 12.5, fontWeight: 650 }}>Extraction controls</div>
        {onClose && (
          <Button variant="ghost" size="sm" iconOnly aria-label="Close extraction controls" onClick={onClose}>
            <X size={14} />
          </Button>
        )}
      </div>

      {connection !== "connected" ? (
        <div style={{ fontSize: 12, color: "var(--syn-warning)", lineHeight: 1.5 }}>
          Connect the local engine to load supported extraction options.
        </div>
      ) : (
        <>
          <Field label="Extraction type" htmlFor="extraction-type">
            <Select
              id="extraction-type"
              value={controls.extractionType}
              disabled={isExtracting}
              onChange={(e) =>
                setControls((prev) => ({ ...prev, extractionType: e.target.value as typeof prev.extractionType }))
              }
            >
              {extractionTypes.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </Select>
          </Field>

          {languages.length > 0 && (
            <Field
              label="OCR languages"
              help="Hold Ctrl/Cmd to select multiple languages."
              htmlFor="ocr-languages"
            >
              <select
                id="ocr-languages"
                multiple
                size={Math.min(5, Math.max(2, languages.length))}
                className="syn-select"
                disabled={isExtracting}
                value={controls.languages}
                onChange={(e) =>
                  setControls((prev) => ({
                    ...prev,
                    languages: Array.from(e.target.selectedOptions).map((o) => o.value),
                  }))
                }
                style={{ height: "auto", padding: 4 }}
              >
                {languages.map((lang) => (
                  <option key={lang} value={lang} style={{ padding: "3px 6px" }}>
                    {lang}
                  </option>
                ))}
              </select>
            </Field>
          )}

          <Field
            label="Pages"
            help="Empty means all pages. Example: 1, 3-5"
            htmlFor="extraction-pages"
          >
            <Input
              id="extraction-pages"
              placeholder="All pages"
              value={controls.pages}
              disabled={isExtracting}
              onChange={(e) => setControls((prev) => ({ ...prev, pages: e.target.value }))}
              className="syn-mono"
            />
          </Field>

          {(supportsText || supportsTables || supportsCharts) && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ fontSize: 11, fontWeight: 650, letterSpacing: "0.05em", textTransform: "uppercase", color: "var(--syn-text-faint)" }}>
                Extract
              </div>
              {supportsText && (
                <Checkbox
                  label="Text"
                  checked={controls.extractText}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, extractText: e.target.checked }))}
                />
              )}
              {supportsTables && (
                <Checkbox
                  label="Tables"
                  checked={controls.extractTables}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, extractTables: e.target.checked }))}
                />
              )}
              {supportsCharts && (
                <Checkbox
                  label="Charts"
                  checked={controls.extractCharts}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, extractCharts: e.target.checked }))}
                />
              )}
            </div>
          )}

          {hasPreprocessing && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ fontSize: 11, fontWeight: 650, letterSpacing: "0.05em", textTransform: "uppercase", color: "var(--syn-text-faint)" }}>
                Preprocessing
              </div>
              {supportsDeskew && (
                <Checkbox
                  label="Deskew"
                  checked={controls.deskew}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, deskew: e.target.checked }))}
                />
              )}
              {supportsDenoise && (
                <Checkbox
                  label="Denoise"
                  checked={controls.denoise}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, denoise: e.target.checked }))}
                />
              )}
              {supportsContrast && (
                <Checkbox
                  label="Contrast enhancement"
                  checked={controls.contrastEnhance}
                  disabled={isExtracting}
                  onChange={(e) => setControls((prev) => ({ ...prev, contrastEnhance: e.target.checked }))}
                />
              )}
            </div>
          )}

          <Field
            label="Advanced settings (JSON)"
            help="Merged into the extraction request options."
            htmlFor="advanced-json"
          >
            <Textarea
              id="advanced-json"
              className="syn-mono"
              placeholder='{"confidence_threshold": 0.7}'
              rows={2}
              value={controls.advancedJson}
              disabled={isExtracting}
              onChange={(e) => setControls((prev) => ({ ...prev, advancedJson: e.target.value }))}
            />
          </Field>
          {advancedError && <div style={{ fontSize: 11.5, color: "var(--syn-danger)" }}>{advancedError}</div>}

          <Field label="Poll interval (ms)" htmlFor="poll-interval">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Input
                id="poll-interval"
                type="number"
                min={200}
                max={5000}
                step={100}
                value={settings.pollIntervalMs}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  if (n >= 200 && n <= 5000) updateSettings({ pollIntervalMs: n });
                }}
                style={{ width: 110 }}
              />
              <Badge tone="neutral">Local polling</Badge>
            </div>
          </Field>
        </>
      )}

      {(isExtracting || job) && (
        <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5 }}>
            <span>{job?.stage ?? job?.status ?? "Starting…"}</span>
            <span className="syn-mono">{job?.progress ?? 0}%</span>
          </div>
          <ProgressBar value={job?.progress ?? 0} label="Extraction progress" />
          {job?.error && (
            <div style={{ fontSize: 11.5, color: "var(--syn-danger)", lineHeight: 1.45 }} role="alert">
              {job.error}
            </div>
          )}
        </div>
      )}

      <div style={{ display: "flex", gap: 8 }}>
        {isExtracting ? (
          <Button
            variant="danger-ghost"
            size="sm"
            leadingIcon={<Square size={13} />}
            onClick={() => void cancelExtraction()}
            style={{ flex: 1 }}
          >
            Cancel
          </Button>
        ) : (
          <Button
            variant="primary"
            size="sm"
            leadingIcon={<Play size={13} />}
            disabled={!activeDocument || connection !== "connected"}
            onClick={() => {
              if (validate()) void startExtraction();
            }}
            style={{ flex: 1 }}
          >
            Start extraction
          </Button>
        )}
        {!isExtracting && job && (
          <Button
            variant="secondary"
            size="sm"
            iconOnly
            aria-label="Retry extraction"
            title="Retry extraction"
            onClick={() => {
              if (validate()) void retryExtraction();
            }}
          >
            <RotateCcw size={14} />
          </Button>
        )}
      </div>
    </div>
  );
}
