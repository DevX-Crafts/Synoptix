"use client";

import { formatDuration } from "@synoptix/api-client";
import { useWorkspace } from "@/lib/workspace-store";

function Item({
  children,
  className,
  style,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <span
      className={className}
      style={{ display: "inline-flex", alignItems: "center", gap: 5, whiteSpace: "nowrap", ...style }}
    >
      {children}
    </span>
  );
}

export function StatusBar() {
  const { page, pageCount, zoom, job, result, connection, health, capabilities } = useWorkspace();
  const duration = result?.durationMs ?? job?.durationMs ?? null;

  return (
    <footer
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
        padding: "0 12px",
        background: "var(--syn-toolbar)",
        borderTop: "1px solid var(--syn-border)",
        fontSize: 11,
        color: "var(--syn-text-muted)",
        overflow: "hidden",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <Item>
          Page <strong style={{ color: "var(--syn-text-secondary)" }}>{pageCount > 0 ? page : 0}</strong> / {pageCount}
        </Item>
        <Item>
          Zoom <strong style={{ color: "var(--syn-text-secondary)" }}>{Math.round(zoom * 100)}%</strong>
        </Item>
        <Item>
          Processing <strong style={{ color: "var(--syn-text-secondary)" }}>{formatDuration(duration)}</strong>
        </Item>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <Item>
          Status <strong style={{ color: "var(--syn-text-secondary)" }}>{job?.status ?? "idle"}</strong>
        </Item>
        <Item>
          <span
            aria-hidden="true"
            style={{
              width: 6,
              height: 6,
              borderRadius: "50%",
              background:
                connection === "connected"
                  ? "var(--syn-success)"
                  : connection === "checking"
                    ? "var(--syn-warning)"
                    : "var(--syn-danger)",
            }}
          />
          <span>
            Engine{" "}
            <strong style={{ color: "var(--syn-text-secondary)" }}>
              {connection === "connected"
                ? `connected${health?.version ? ` · v${health.version}` : ""}`
                : connection === "checking"
                  ? "checking"
                  : "offline"}
            </strong>
          </span>
        </Item>
        {capabilities?.formats.length ? (
          <Item className="syn-mono" style={{ fontSize: 10 }}>
            {capabilities.formats.length} formats
          </Item>
        ) : null}
      </div>
    </footer>
  );
}
