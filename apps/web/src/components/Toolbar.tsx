"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import {
  Download,
  Eye,
  EyeOff,
  Maximize2,
  Minus,
  Monitor,
  Moon,
  Plus,
  SlidersHorizontal,
  Sun,
  ZoomIn,
} from "lucide-react";
import { Badge, Button, Tooltip } from "@synoptix/ui";
import { useWorkspace } from "@/lib/workspace-store";

export function Toolbar({ onExport }: { onExport: () => void }) {
  const {
    activeDocument,
    job,
    result,
    zoom,
    setZoom,
    zoomMode,
    setZoomMode,
    settings,
    updateSettings,
    showControls,
    setShowControls,
    connection,
  } = useWorkspace();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);
  React.useEffect(() => setMounted(true), []);

  const statusTone =
    job?.status === "completed"
      ? "success"
      : job?.status === "failed"
        ? "danger"
        : job?.status === "running" || job?.status === "queued"
          ? "accent"
          : connection === "connected"
            ? "success"
            : "warning";

  const statusText =
    job?.status === "completed"
      ? "Extracted"
      : job?.status === "failed"
        ? "Failed"
        : job?.status === "cancelled"
          ? "Cancelled"
          : job?.status === "running"
            ? `${job.stage ?? "Processing"} · ${job.progress}%`
            : job?.status === "queued"
              ? "Queued"
              : connection === "connected"
                ? "Ready"
                : "Engine offline";

  return (
    <header
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
        padding: "0 14px",
        background: "var(--syn-toolbar)",
        borderBottom: "1px solid var(--syn-border)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0, flex: 1 }}>
        <div
          style={{
            fontSize: 13,
            fontWeight: 600,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
          title={activeDocument?.record.name}
        >
          {activeDocument?.record.name ?? "No document open"}
        </div>
        <Badge tone={statusTone} aria-live="polite">
          {statusText}
        </Badge>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <div
          role="group"
          aria-label="Zoom controls"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 2,
            border: "1px solid var(--syn-border)",
            borderRadius: "var(--syn-radius-md)",
            padding: 2,
            background: "var(--syn-bg-subtle)",
          }}
        >
          <Tooltip text="Zoom out">
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Zoom out"
              onClick={() => setZoom(zoom - 0.25)}
              disabled={!activeDocument}
            >
              <Minus size={14} />
            </Button>
          </Tooltip>
          <span
            className="syn-mono"
            style={{ fontSize: 11.5, minWidth: 44, textAlign: "center", color: "var(--syn-text-secondary)" }}
          >
            {Math.round(zoom * 100)}%
          </span>
          <Tooltip text="Zoom in">
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Zoom in"
              onClick={() => setZoom(zoom + 0.25)}
              disabled={!activeDocument}
            >
              <Plus size={14} />
            </Button>
          </Tooltip>
          <div style={{ width: 1, height: 18, background: "var(--syn-border)", margin: "0 2px" }} />
          <Tooltip text="Fit to width">
            <Button
              variant={zoomMode === "fit-width" ? "subtle" : "ghost"}
              size="sm"
              iconOnly
              aria-label="Fit to width"
              aria-pressed={zoomMode === "fit-width"}
              onClick={() => setZoomMode("fit-width")}
              disabled={!activeDocument}
            >
              <Maximize2 size={13} />
            </Button>
          </Tooltip>
          <Tooltip text="Fit to page">
            <Button
              variant={zoomMode === "fit-page" ? "subtle" : "ghost"}
              size="sm"
              iconOnly
              aria-label="Fit to page"
              aria-pressed={zoomMode === "fit-page"}
              onClick={() => setZoomMode("fit-page")}
              disabled={!activeDocument}
            >
              <ZoomIn size={13} />
            </Button>
          </Tooltip>
        </div>

        <Tooltip text={settings.showOverlays ? "Hide evidence overlays" : "Show evidence overlays"}>
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label="Toggle evidence overlays"
            aria-pressed={settings.showOverlays}
            onClick={() => updateSettings({ showOverlays: !settings.showOverlays })}
          >
            {settings.showOverlays ? <Eye size={15} /> : <EyeOff size={15} />}
          </Button>
        </Tooltip>

        <Tooltip text="Extraction options">
          <Button
            variant={showControls ? "subtle" : "ghost"}
            size="sm"
            iconOnly
            aria-label="Extraction options"
            aria-expanded={showControls}
            onClick={() => setShowControls(!showControls)}
          >
            <SlidersHorizontal size={15} />
          </Button>
        </Tooltip>

        <Tooltip text={result ? "Export results" : "Run an extraction first"}>
          <Button
            variant="primary"
            size="sm"
            leadingIcon={<Download size={14} />}
            onClick={onExport}
            disabled={!result}
          >
            Export
          </Button>
        </Tooltip>

        <label style={{ position: "relative", display: "inline-flex" }}>
          <select
            aria-label="Color theme"
            value={mounted ? (theme ?? "system") : "system"}
            onChange={(e) => setTheme(e.target.value)}
            className="syn-select"
            style={{ width: 34, height: 28, padding: 0, textAlign: "center", cursor: "pointer" }}
            title="Theme"
          >
            <option value="system">System</option>
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
          <span
            aria-hidden="true"
            style={{
              position: "absolute",
              inset: 0,
              display: "grid",
              placeItems: "center",
              pointerEvents: "none",
              color: "var(--syn-text-secondary)",
            }}
          >
            {!mounted || theme === "system" ? (
              <Monitor size={14} />
            ) : theme === "light" ? (
              <Sun size={14} />
            ) : (
              <Moon size={14} />
            )}
          </span>
        </label>
      </div>
    </header>
  );
}
