"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import {
  FileText,
  History,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { formatBytes, formatDuration } from "@synoptix/api-client";
import { Badge, Button, EmptyState, Field, Input, Panel } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function RecentView() {
  const { recentDocuments, selectDocument, removeRecentDocument, newExtraction } = useWorkspace();
  return (
    <div className="syn-scroll" style={{ flex: 1, overflowY: "auto", padding: 28 }}>
      <div style={{ maxWidth: 860, margin: "0 auto" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 18 }}>
          <div>
            <h1 style={{ fontSize: 18, fontWeight: 650, margin: 0 }}>Recent documents</h1>
            <p style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: "5px 0 0" }}>
              Document metadata is stored locally in your browser. Files are not copied to any cloud service.
            </p>
          </div>
          <Button variant="primary" size="sm" onClick={newExtraction}>
            New extraction
          </Button>
        </div>
        {recentDocuments.length === 0 ? (
          <Panel>
            <EmptyState
              icon={<FileText size={18} />}
              title="No recent documents"
              description="Documents you upload in this workspace appear here."
            />
          </Panel>
        ) : (
          <Panel style={{ overflow: "hidden" }}>
            {recentDocuments.map((doc, index) => (
              <div
                key={doc.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "12px 14px",
                  borderTop: index > 0 ? "1px solid var(--syn-border)" : undefined,
                }}
              >
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: "var(--syn-radius-md)",
                    display: "grid",
                    placeItems: "center",
                    background: "var(--syn-bg-muted)",
                    color: "var(--syn-text-secondary)",
                    flexShrink: 0,
                  }}
                >
                  <FileText size={15} />
                </div>
                <button
                  type="button"
                  onClick={() => void selectDocument(doc)}
                  style={{
                    flex: 1,
                    minWidth: 0,
                    border: "none",
                    background: "transparent",
                    color: "var(--syn-text)",
                    textAlign: "left",
                    cursor: "pointer",
                    padding: 0,
                  }}
                >
                  <div style={{ fontSize: 13, fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {doc.name}
                  </div>
                  <div style={{ fontSize: 11, color: "var(--syn-text-faint)", marginTop: 3 }}>
                    {formatBytes(doc.sizeBytes)} · {doc.pageCount > 0 ? `${doc.pageCount} page(s)` : "pages unknown"} · {formatDate(doc.createdAt)}
                  </div>
                </button>
                <Button
                  variant="ghost"
                  size="sm"
                  iconOnly
                  aria-label={`Delete ${doc.name} from engine`}
                  title="Delete from engine and recent list"
                  onClick={() => void removeRecentDocument(doc.id)}
                >
                  <Trash2 size={14} />
                </Button>
              </div>
            ))}
          </Panel>
        )}
      </div>
    </div>
  );
}

export function HistoryView() {
  const { history, loadJob, clearHistory, connection, client } = useWorkspace();
  const [jobId, setJobId] = React.useState("");
  const [loading, setLoading] = React.useState(false);

  return (
    <div className="syn-scroll" style={{ flex: 1, overflowY: "auto", padding: 28 }}>
      <div style={{ maxWidth: 860, margin: "0 auto" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 18, gap: 12, flexWrap: "wrap" }}>
          <div>
            <h1 style={{ fontSize: 18, fontWeight: 650, margin: 0 }}>Extraction history</h1>
            <p style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: "5px 0 0" }}>
              Track local extraction jobs and reopen completed results.
            </p>
          </div>
          {history.length > 0 && (
            <Button variant="ghost" size="sm" leadingIcon={<Trash2 size={13} />} onClick={clearHistory}>
              Clear list
            </Button>
          )}
        </div>

        <Panel style={{ padding: 14, marginBottom: 14, display: "flex", gap: 8, alignItems: "center" }}>
          <Input
            aria-label="Load job by ID"
            placeholder="Load job by ID from the engine…"
            className="syn-mono"
            value={jobId}
            onChange={(e) => setJobId(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && jobId.trim()) {
                setLoading(true);
                void loadJob(jobId.trim()).finally(() => setLoading(false));
              }
            }}
          />
          <Button
            variant="secondary"
            size="sm"
            loading={loading}
            disabled={!jobId.trim() || connection !== "connected"}
            onClick={() => {
              setLoading(true);
              void loadJob(jobId.trim()).finally(() => setLoading(false));
            }}
          >
            Load
          </Button>
        </Panel>

        {history.length === 0 ? (
          <Panel>
            <EmptyState icon={<History size={18} />} title="No extractions yet" description="Run an extraction to record job history here." />
          </Panel>
        ) : (
          <Panel style={{ overflow: "hidden" }}>
            {history.map((entry, index) => (
              <div
                key={entry.jobId}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "12px 14px",
                  borderTop: index > 0 ? "1px solid var(--syn-border)" : undefined,
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {entry.documentName}
                  </div>
                  <div className="syn-mono" style={{ fontSize: 10.5, color: "var(--syn-text-faint)", marginTop: 3 }}>
                    {entry.jobId} · {formatDate(entry.createdAt)} · {formatDuration(entry.durationMs)}
                  </div>
                  {entry.error && (
                    <div style={{ fontSize: 11.5, color: "var(--syn-danger)", marginTop: 4 }}>{entry.error}</div>
                  )}
                </div>
                <Badge
                  tone={
                    entry.status === "completed"
                      ? "success"
                      : entry.status === "failed"
                        ? "danger"
                        : entry.status === "cancelled"
                          ? "warning"
                          : "accent"
                  }
                >
                  {entry.status}
                </Badge>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!entry.jobId}
                  onClick={() => void loadJob(entry.jobId)}
                >
                  Open
                </Button>
              </div>
            ))}
          </Panel>
        )}
        {connection === "connected" && (
          <p style={{ fontSize: 11, color: "var(--syn-text-faint)", marginTop: 10 }}>
            Engine base: <span className="syn-mono">{client.baseUrl}</span>
          </p>
        )}
      </div>
    </div>
  );
}

export function SettingsView() {
  const {
    settings,
    updateSettings,
    connection,
    connectionError,
    health,
    capabilities,
    refreshEngine,
  } = useWorkspace();
  const { theme, setTheme } = useTheme();
  const [draftEngineUrl, setDraftEngineUrl] = React.useState<string | null>(null);
  const [saved, setSaved] = React.useState(false);
  const engineUrl = draftEngineUrl ?? settings.engineUrl;

  function saveEngineUrl() {
    const trimmed = engineUrl.trim().replace(/\/+$/, "");
    if (!trimmed) return;
    setDraftEngineUrl(null);
    updateSettings({ engineUrl: trimmed });
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
    // refreshEngine fires via the client memo effect.
  }

  return (
    <div className="syn-scroll" style={{ flex: 1, overflowY: "auto", padding: 28 }}>
      <div style={{ maxWidth: 680, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
        <div>
          <h1 style={{ fontSize: 18, fontWeight: 650, margin: 0 }}>Settings</h1>
          <p style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: "5px 0 0" }}>
            Local connection and workspace preferences.
          </p>
        </div>

        <Panel style={{ padding: 18, display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ fontSize: 13, fontWeight: 650 }}>Local engine</div>
            <Badge tone={connection === "connected" ? "success" : connection === "checking" ? "warning" : "danger"}>
              {connection}
            </Badge>
          </div>
          <Field label="Engine address" htmlFor="engine-url" help="FastAPI base URL. Documents are sent only to this address.">
            <div style={{ display: "flex", gap: 8 }}>
              <Input
                id="engine-url"
                className="syn-mono"
                value={engineUrl}
                onChange={(e) => setDraftEngineUrl(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && saveEngineUrl()}
              />
              <Button variant="secondary" size="md" onClick={saveEngineUrl}>
                {saved ? "Saved" : "Save"}
              </Button>
            </div>
          </Field>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <Button variant="ghost" size="sm" leadingIcon={<RefreshCw size={13} />} onClick={() => void refreshEngine()}>
              Check connection
            </Button>
            {connectionError && (
              <span style={{ fontSize: 11.5, color: "var(--syn-danger)" }}>{connectionError}</span>
            )}
          </div>
          {connection === "connected" && (
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0,1fr))", gap: 8, fontSize: 12 }}>
              <div className="syn-mono" style={{ color: "var(--syn-text-muted)" }}>
                status: {health?.status ?? "unknown"}
              </div>
              <div className="syn-mono" style={{ color: "var(--syn-text-muted)" }}>
                version: {health?.version ?? "—"}
              </div>
              <div style={{ gridColumn: "1 / -1", color: "var(--syn-text-muted)" }}>
                formats: {capabilities?.formats.join(", ") || "none advertised"}
              </div>
              <div style={{ gridColumn: "1 / -1", color: "var(--syn-text-muted)" }}>
                OCR languages: {capabilities?.ocrLanguages.join(", ") || "none advertised"}
              </div>
            </div>
          )}
        </Panel>

        <Panel style={{ padding: 18, display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ fontSize: 13, fontWeight: 650 }}>Appearance & behavior</div>
          <Field label="Theme" htmlFor="settings-theme">
            <select
              id="settings-theme"
              className="syn-select"
              value={theme ?? "system"}
              onChange={(e) => setTheme(e.target.value)}
            >
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </Field>
          <label className="syn-checkbox">
            <input
              type="checkbox"
              checked={settings.showOverlays}
              onChange={(e) => updateSettings({ showOverlays: e.target.checked })}
            />
            <span>Show bounding box overlays by default</span>
          </label>
          <Field label="Job polling interval (ms)" htmlFor="settings-poll">
            <Input
              id="settings-poll"
              type="number"
              min={200}
              max={5000}
              step={100}
              value={settings.pollIntervalMs}
              onChange={(e) => {
                const n = Number(e.target.value);
                if (n >= 200 && n <= 5000) updateSettings({ pollIntervalMs: n });
              }}
              style={{ width: 140 }}
            />
          </Field>
        </Panel>

        <Panel style={{ padding: 16, display: "flex", gap: 10, alignItems: "flex-start" }}>
          <ShieldCheck size={16} style={{ color: "var(--syn-success)", flexShrink: 0, marginTop: 1 }} />
          <div style={{ fontSize: 12, color: "var(--syn-text-muted)", lineHeight: 1.6 }}>
            <strong style={{ color: "var(--syn-text)" }}>Local-first by design.</strong> Synoptix has no
            telemetry, no accounts and no cloud upload path. Your documents are sent only to the local
            engine address configured above.
          </div>
        </Panel>
      </div>
    </div>
  );
}
