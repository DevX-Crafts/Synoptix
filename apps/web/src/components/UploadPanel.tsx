"use client";

import * as React from "react";
import { AlertCircle, FileUp, RefreshCw, UploadCloud, X } from "lucide-react";
import { formatBytes } from "@synoptix/api-client";
import { Badge, Button, EmptyState, ErrorState, ProgressBar, Spinner } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";

export function UploadPanel({ compact = false }: { compact?: boolean }) {
  const {
    capabilities,
    connection,
    connectionError,
    refreshEngine,
    uploadFiles,
    uploads,
    cancelUpload,
    retryUpload,
    removeUpload,
  } = useWorkspace();
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = React.useState(false);

  const accept = capabilities?.formats.length
    ? capabilities.formats.map((f) => `.${f}`).join(",")
    : undefined;

  function onDrop(event: React.DragEvent) {
    event.preventDefault();
    setDragging(false);
    if (connection !== "connected") return;
    void uploadFiles(Array.from(event.dataTransfer.files));
  }

  return (
    <div style={{ padding: compact ? 12 : 28, width: "100%", maxWidth: compact ? "none" : 660, margin: "0 auto" }}>
      {connection !== "connected" && (
        <div style={{ marginBottom: 16 }}>
          <ErrorState
            title={connection === "checking" ? "Connecting to local engine" : "Extraction engine unavailable"}
            description={
              connection === "checking"
                ? "Reading health and capabilities from the local engine…"
                : (connectionError ??
                  "Start the Synoptix local extraction engine, then retry the connection. No documents are sent anywhere else.")
            }
            action={
              connection === "unavailable" ? (
                <Button
                  variant="secondary"
                  size="sm"
                  leadingIcon={<RefreshCw size={14} />}
                  onClick={() => void refreshEngine()}
                >
                  Retry connection
                </Button>
              ) : (
                <Spinner />
              )
            }
          />
        </div>
      )}

      <div
        className="syn-dropzone"
        data-dragging={dragging}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
        }}
        onDrop={onDrop}
        style={{ padding: compact ? "20px 16px" : "40px 28px", textAlign: "center" }}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={accept}
          style={{ display: "none" }}
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = "";
            void uploadFiles(files);
          }}
          aria-label="Choose documents to upload"
        />
        <div
          style={{
            width: 40,
            height: 40,
            margin: "0 auto 12px",
            borderRadius: "var(--syn-radius-lg)",
            display: "grid",
            placeItems: "center",
            background: "var(--syn-accent-subtle)",
            color: "var(--syn-accent)",
            border: "1px solid var(--syn-accent-border)",
          }}
        >
          <UploadCloud size={19} />
        </div>
        <div style={{ fontSize: 14, fontWeight: 650 }}>Drop documents here</div>
        <p style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: "6px 0 14px", lineHeight: 1.55 }}>
          Images and PDFs are processed locally by the Synoptix engine.
        </p>
        <Button
          variant="secondary"
          size="sm"
          leadingIcon={<FileUp size={14} />}
          disabled={connection !== "connected"}
          onClick={() => inputRef.current?.click()}
        >
          Choose files
        </Button>
        <div style={{ marginTop: 16, display: "flex", flexWrap: "wrap", gap: 5, justifyContent: "center" }}>
          {capabilities?.formats.length ? (
            capabilities.formats.map((f) => (
              <Badge key={f} tone="accent" className="syn-mono">
                .{f.toUpperCase()}
              </Badge>
            ))
          ) : (
            <span style={{ fontSize: 11, color: "var(--syn-text-faint)" }}>
              Supported formats come from the engine capabilities endpoint.
            </span>
          )}
        </div>
        {capabilities?.maxFileSizeBytes && (
          <p style={{ fontSize: 11, color: "var(--syn-text-faint)", marginTop: 10 }}>
            Maximum file size: {formatBytes(capabilities.maxFileSizeBytes)}
          </p>
        )}
      </div>

      {uploads.length > 0 && (
        <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ fontSize: 11, fontWeight: 650, letterSpacing: "0.06em", textTransform: "uppercase", color: "var(--syn-text-faint)" }}>
            Uploads
          </div>
          {uploads.map((task) => (
            <div
              key={task.id}
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 7,
                padding: "10px 12px",
                background: "var(--syn-bg-elevated)",
                border: "1px solid var(--syn-border)",
                borderRadius: "var(--syn-radius-md)",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 9, minWidth: 0 }}>
                <span style={{ flexShrink: 0, color: "var(--syn-text-muted)" }}>
                  {task.status === "uploading" ? <Spinner /> : <FileUp size={15} />}
                </span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 550, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {task.name}
                  </div>
                  <div style={{ fontSize: 11, color: "var(--syn-text-faint)" }}>
                    {formatBytes(task.size)}
                    {task.status === "uploading" ? ` · ${task.progress}%` : ""}
                  </div>
                </div>
                <Badge
                  tone={
                    task.status === "done"
                      ? "success"
                      : task.status === "error"
                        ? "danger"
                        : task.status === "cancelled"
                          ? "warning"
                          : "accent"
                  }
                >
                  {task.status}
                </Badge>
                {task.status === "uploading" ? (
                  <Button variant="ghost" size="sm" iconOnly aria-label={`Cancel upload of ${task.name}`} onClick={() => cancelUpload(task.id)}>
                    <X size={14} />
                  </Button>
                ) : (
                  <>
                    {task.status === "error" && (
                      <Button variant="ghost" size="sm" iconOnly aria-label={`Retry upload of ${task.name}`} onClick={() => void retryUpload(task.id)}>
                        <RefreshCw size={14} />
                      </Button>
                    )}
                    <Button variant="ghost" size="sm" iconOnly aria-label={`Dismiss ${task.name}`} onClick={() => removeUpload(task.id)}>
                      <X size={14} />
                    </Button>
                  </>
                )}
              </div>
              {task.status === "uploading" && <ProgressBar value={task.progress} label={`Uploading ${task.name}`} />}
              {task.error && (
                <div style={{ display: "flex", gap: 6, fontSize: 11.5, color: "var(--syn-danger)", alignItems: "flex-start" }}>
                  <AlertCircle size={13} style={{ flexShrink: 0, marginTop: 1 }} />
                  <span>{task.error}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {compact && uploads.length === 0 && (
        <EmptyState title="No uploads in progress" description="Drop a file anywhere in the workspace to upload it." />
      )}
    </div>
  );
}
