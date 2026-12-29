"use client";

import * as React from "react";
import Link from "next/link";
import {
  BookOpen,
  Clock3,
  FileStack,
  LayoutGrid,
  Plus,
  Settings2,
} from "lucide-react";
import { SYNOPTIX_VERSION } from "@synoptix/types";
import { useWorkspace, type WorkspaceView } from "@/lib/workspace-store";
import { Tooltip } from "@synoptix/ui";

function SynoptixMark({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <rect x="1" y="1" width="26" height="26" rx="7" fill="var(--syn-accent)" />
      <path
        d="M19.4 9.1c-1.1-1-2.6-1.6-4.3-1.6-3 0-5.1 1.5-5.1 3.7 0 2.1 1.7 3 4.7 3.6l1.6.3c1.6.3 2.3.7 2.3 1.5 0 .9-.9 1.5-2.4 1.5-1.6 0-3-.6-4.1-1.7"
        stroke="#fff"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="20.1" cy="18.9" r="1.4" fill="#fff" opacity="0.85" />
    </svg>
  );
}

const NAV: ReadonlyArray<{
  id: WorkspaceView;
  label: string;
  icon: (props: { size?: number; style?: React.CSSProperties }) => React.ReactNode;
}> = [
  { id: "workspace", label: "Workspace", icon: LayoutGrid },
  { id: "recent", label: "Recent documents", icon: FileStack },
  { id: "history", label: "Extraction history", icon: Clock3 },
  { id: "settings", label: "Settings", icon: Settings2 },
];

export function Sidebar() {
  const {
    view,
    setView,
    newExtraction,
    recentDocuments,
    history,
    connection,
    refreshEngine,
  } = useWorkspace();

  return (
    <aside
      className="syn-sidebar"
      style={{
        background: "var(--syn-sidebar)",
        borderRight: "1px solid var(--syn-border)",
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
      }}
      aria-label="Primary navigation"
    >
      <div
        style={{
          height: 48,
          display: "flex",
          alignItems: "center",
          gap: 10,
          padding: "0 14px",
          borderBottom: "1px solid var(--syn-border)",
        }}
      >
        <SynoptixMark />
        <div className="syn-sidebar-brand-text" style={{ minWidth: 0 }}>
          <div style={{ fontSize: 14, fontWeight: 700, letterSpacing: "-0.02em" }}>Synoptix</div>
          <div style={{ fontSize: 9.5, color: "var(--syn-text-faint)", letterSpacing: "0.04em" }}>
            VISUAL DATA INTELLIGENCE
          </div>
        </div>
      </div>

      <div style={{ padding: "12px 10px", display: "flex", flexDirection: "column", gap: 10 }}>
        <Tooltip text="Start a new extraction">
          <button
            type="button"
            className="syn-btn syn-btn--primary syn-btn--md"
            onClick={newExtraction}
            aria-label="New extraction"
            style={{ width: "100%" }}
          >
            <Plus size={15} />
            <span className="syn-sidebar-label">New extraction</span>
          </button>
        </Tooltip>
      </div>

      <nav style={{ padding: "2px 10px", display: "flex", flexDirection: "column", gap: 2 }} aria-label="Workspace sections">
        <div
          className="syn-sidebar-section-title"
          style={{
            fontSize: 10,
            fontWeight: 650,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "var(--syn-text-faint)",
            padding: "10px 10px 6px",
          }}
        >
          Workspace
        </div>
        {NAV.map((item) => {
          const Icon = item.icon;
          const count =
            item.id === "recent" ? recentDocuments.length : item.id === "history" ? history.length : 0;
          return (
            <Tooltip key={item.id} text={item.label}>
              <button
                type="button"
                className="syn-sidebar-item"
                data-active={view === item.id}
                aria-current={view === item.id ? "page" : undefined}
                onClick={() => setView(item.id)}
                aria-label={item.label}
              >
                <Icon size={15} style={{ flexShrink: 0 }} />
                <span className="syn-sidebar-label" style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis" }}>
                  {item.label}
                </span>
                {count > 0 && (
                  <span
                    className="syn-sidebar-label"
                    style={{ fontSize: 10.5, color: "var(--syn-text-faint)" }}
                  >
                    {count}
                  </span>
                )}
              </button>
            </Tooltip>
          );
        })}
        <Tooltip text="Documentation">
          <Link
            href="/guide"
            className="syn-sidebar-item"
            aria-label="Documentation"
            style={{ textDecoration: "none" }}
          >
            <BookOpen size={15} style={{ flexShrink: 0 }} />
            <span className="syn-sidebar-label">Documentation</span>
          </Link>
        </Tooltip>
      </nav>

      <div style={{ marginTop: "auto", padding: "10px 10px 12px", borderTop: "1px solid var(--syn-border)" }}>
        <button
          type="button"
          onClick={() => void refreshEngine()}
          title="Check local engine connection"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            width: "100%",
            padding: "7px 8px",
            borderRadius: "var(--syn-radius-md)",
            border: "none",
            background: "transparent",
            color: "var(--syn-text-muted)",
            cursor: "pointer",
            fontSize: 11.5,
            textAlign: "left",
          }}
        >
          <span
            aria-hidden="true"
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              flexShrink: 0,
              background:
                connection === "connected"
                  ? "var(--syn-success)"
                  : connection === "checking"
                    ? "var(--syn-warning)"
                    : "var(--syn-danger)",
              boxShadow:
                connection === "connected" ? "0 0 0 3px var(--syn-success-subtle)" : undefined,
            }}
          />
          <span className="syn-sidebar-label" style={{ flex: 1 }}>
            {connection === "connected" ? "Local engine online" : connection === "checking" ? "Connecting…" : "Engine offline"}
          </span>
          <span className="syn-sidebar-label syn-mono" style={{ fontSize: 10 }}>
            v{SYNOPTIX_VERSION}
          </span>
        </button>
      </div>
    </aside>
  );
}
