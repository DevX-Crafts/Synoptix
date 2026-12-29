"use client";

import { useRef, useState } from "react";
import type { ComponentProps, ReactNode } from "react";

export function CodeBlock({ children, ...props }: ComponentProps<"pre"> & { children?: ReactNode }) {
  const preRef = useRef<HTMLPreElement>(null);
  const [status, setStatus] = useState("");

  async function copy() {
    const text = preRef.current?.innerText;
    if (!text) {
      setStatus("No code to copy");
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copied");
    } catch {
      setStatus("Copy failed");
    }
  }

  return (
    <div className="doc-code-block">
      <button type="button" className="doc-copy-button" onClick={copy} aria-label="Copy code">
        {status || "Copy"}
      </button>
      <pre {...props} ref={preRef} className={`doc-pre ${props.className ?? ""}`.trim()}>
        {children}
      </pre>
    </div>
  );
}
