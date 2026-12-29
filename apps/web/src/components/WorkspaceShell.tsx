"use client";

import * as React from "react";
import { DocumentViewer } from "./DocumentViewer";
import { ExportDialog } from "./ExportDialog";
import { ResultPanel } from "./ResultPanel";
import { Sidebar } from "./Sidebar";
import { StatusBar } from "./StatusBar";
import { Toolbar } from "./Toolbar";
import { HistoryView, RecentView, SettingsView } from "./SecondaryViews";
import { WorkspaceProvider, useWorkspace } from "@/lib/workspace-store";

const SPLIT_KEY = "synoptix.split.v1";

function WorkspaceContent() {
  const { view, result } = useWorkspace();
  const [resultsWidth, setResultsWidth] = React.useState(420);
  const [dragging, setDragging] = React.useState(false);
  const [exportOpen, setExportOpen] = React.useState(false);
  const splitRef = React.useRef<HTMLDivElement>(null);

  // Restore saved split width from browser storage after hydration.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  React.useEffect(() => {
    try {
      const saved = Number(window.localStorage.getItem(SPLIT_KEY));
      if (saved >= 280 && saved <= 900) setResultsWidth(saved);
    } catch {
      // ignore
    }
  }, []);

  React.useEffect(() => {
    try {
      window.localStorage.setItem(SPLIT_KEY, String(resultsWidth));
    } catch {
      // ignore
    }
  }, [resultsWidth]);

  React.useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "e" && result) {
        event.preventDefault();
        setExportOpen(true);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [result]);

  function onHandlePointerDown(event: React.PointerEvent) {
    event.preventDefault();
    setDragging(true);
    const rect = splitRef.current?.getBoundingClientRect();
    if (!rect) return;
    const onMove = (e: PointerEvent) => {
      setResultsWidth(Math.max(280, Math.min(rect.width - 280, rect.width - (e.clientX - rect.left))));
    };
    const onUp = () => {
      setDragging(false);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp, { once: true });
  }

  return (
    <div className="syn-app">
      <Sidebar />
      <div className="syn-main-column">
        <Toolbar onExport={() => setExportOpen(true)} />
        {view === "recent" ? (
          <RecentView />
        ) : view === "history" ? (
          <HistoryView />
        ) : view === "settings" ? (
          <SettingsView />
        ) : (
          <div ref={splitRef} className="syn-workspace-split">
            <div className="syn-split-pane" style={{ flex: 1 }}>
              <DocumentViewer />
            </div>
            <div
              className="syn-split-handle"
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize results panel"
              aria-valuenow={resultsWidth}
              data-dragging={dragging}
              onPointerDown={onHandlePointerDown}
              onKeyDown={(event) => {
                if (event.key === "ArrowLeft") setResultsWidth((w) => Math.min(900, w + 24));
                if (event.key === "ArrowRight") setResultsWidth((w) => Math.max(280, w - 24));
              }}
              tabIndex={0}
            />
            <div className="syn-split-pane" style={{ width: resultsWidth, flexShrink: 0, borderLeft: "1px solid var(--syn-border)" }}>
              <ResultPanel onExport={() => setExportOpen(true)} />
            </div>
          </div>
        )}
        <StatusBar />
      </div>
      <ExportDialog open={exportOpen} onClose={() => setExportOpen(false)} />
    </div>
  );
}

export function WorkspaceShell() {
  return (
    <WorkspaceProvider>
      <WorkspaceContent />
    </WorkspaceProvider>
  );
}
