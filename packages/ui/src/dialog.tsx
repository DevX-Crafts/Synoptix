"use client";

import * as React from "react";
import { X } from "lucide-react";
import { Button } from "./primitives";

export function Dialog({
  open,
  onClose,
  title,
  description,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children?: React.ReactNode;
  footer?: React.ReactNode;
}) {
  const panelRef = React.useRef<HTMLDivElement>(null);
  const previousFocus = React.useRef<HTMLElement | null>(null);

  React.useEffect(() => {
    if (!open) return;
    previousFocus.current = document.activeElement as HTMLElement | null;
    const previouslyOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.stopPropagation();
        onClose();
      }
      if (event.key === "Tab" && panelRef.current) {
        const focusable = panelRef.current.querySelectorAll<HTMLElement>(
          'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
        );
        if (focusable.length === 0) return;
        const first = focusable[0]!;
        const last = focusable[focusable.length - 1]!;
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", onKeyDown);
    const timer = setTimeout(() => {
      panelRef.current?.querySelector<HTMLElement>("button, input, select, textarea")?.focus();
    }, 0);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previouslyOverflow;
      previousFocus.current?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="syn-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={panelRef}
        className="syn-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="syn-dialog-title"
        aria-describedby={description ? "syn-dialog-desc" : undefined}
      >
        <div
          style={{
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "space-between",
            gap: 16,
            padding: "18px 20px 14px",
          }}
        >
          <div>
            <h2 id="syn-dialog-title" style={{ fontSize: 15, fontWeight: 650, margin: 0 }}>
              {title}
            </h2>
            {description && (
              <p
                id="syn-dialog-desc"
                style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: "6px 0 0", lineHeight: 1.5 }}
              >
                {description}
              </p>
            )}
          </div>
          <Button variant="ghost" size="sm" iconOnly onClick={onClose} aria-label="Close dialog">
            <X size={15} />
          </Button>
        </div>
        {children && <div style={{ padding: "0 20px 18px" }}>{children}</div>}
        {footer && (
          <div
            style={{
              display: "flex",
              justifyContent: "flex-end",
              gap: 8,
              padding: "12px 20px",
              borderTop: "1px solid var(--syn-border)",
              background: "var(--syn-bg-subtle)",
            }}
          >
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
