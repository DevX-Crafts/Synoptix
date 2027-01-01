"use client";

import { useEffect, useState } from "react";
import { Check, ScanLine } from "lucide-react";

const stages = [
  { name: "Upload", detail: "PNG / JPEG / TIFF / WebP / BMP / PDF" },
  { name: "Analyze", detail: "Layout and page analysis" },
  { name: "Extract", detail: "OCR, native PDF text and table structure" },
  { name: "Verify", detail: "Bounding boxes and provenance" },
  { name: "Export", detail: "JSON, CSV or XLSX" },
];

export function LandingDemo() {
  const [active, setActive] = useState(0);

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;
    const timer = window.setInterval(() => setActive((value) => (value + 1) % stages.length), 2200);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="landing-demo" aria-label="Verified Synoptix extraction workflow demonstration">
      <div className="demo-window-bar">
        <span className="demo-dots" aria-hidden="true"><i /><i /><i /></span>
        <span>Synoptix workspace</span>
        <span className="demo-status"><i /> Engine ready</span>
      </div>
      <div className="demo-workspace">
        <aside className="demo-document" aria-label="Conceptual source document preview">
          <div className="demo-page-label">DOCUMENT / PAGE 1</div>
          <div className="demo-paper">
            <div className="demo-paper-heading">Quarterly operations</div>
            <div className="demo-paper-meta">SYNOPTIX OCR 4821</div>
            <div className="demo-table">
              {[
                ["Region", "Status"],
                ["North", "Verified"],
                ["South", "Verified"],
                ["West", "Review"],
              ].map((row, rowIndex) => (
                <div className="demo-table-row" key={row.join("-")}>
                  {row.map((cell, cellIndex) => (
                    <span className={rowIndex === 0 ? "demo-header" : ""} key={cellIndex}>{cell}</span>
                  ))}
                </div>
              ))}
            </div>
            <span className={`demo-region demo-region-${active}`} aria-hidden="true"><ScanLine /></span>
          </div>
        </aside>
        <aside className="demo-results" aria-label="Demonstration status">
          <div className="demo-results-head">
            <span>Extraction pipeline</span>
            <b>{active + 1}/{stages.length}</b>
          </div>
          <div className="demo-stages">
            {stages.map((stage, index) => (
              <button
                type="button"
                className={index === active ? "active" : index < active ? "complete" : ""}
                onClick={() => setActive(index)}
                key={stage.name}
              >
                <span className="demo-stage-icon">{index < active ? <Check size={12} /> : index + 1}</span>
                <span><b>{stage.name}</b><small>{stage.detail}</small></span>
              </button>
            ))}
          </div>
          <div className="demo-evidence">
            <span>Evidence</span>
            <code>{'{ "confidence": null, "bbox": "0..1" }'}</code>
          </div>
        </aside>
      </div>
    </div>
  );
}
