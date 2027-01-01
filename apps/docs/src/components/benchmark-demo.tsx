"use client";

import { useState } from "react";
import benchmark from "../../../../benchmarks/extraction/results/latest.json";

const views = ["OCR", "PDF", "Chart"] as const;

export function BenchmarkDemo() {
  const [active, setActive] = useState<(typeof views)[number]>("OCR");
  const fixture = benchmark.fixtures as {
    image_ocr: { exact_match: boolean; recognized_text: string; character_error_rate: number };
    native_pdf: { text_match: boolean; page_sources: string[] };
    chart: { candidate_count: number; types: string[]; series_were_fabricated: boolean };
  };
  return (
    <section className="benchmark-demo" aria-label="Verified benchmark demonstration">
      <div className="benchmark-tabs" role="tablist" aria-label="Benchmark fixture">
        {views.map((view) => (
          <button
            type="button"
            role="tab"
            aria-selected={active === view}
            className={active === view ? "active" : ""}
            onClick={() => setActive(view)}
            key={view}
          >
            {view}
          </button>
        ))}
      </div>
      <div className="benchmark-panel" role="tabpanel">
        {active === "OCR" && (
          <>
            <div className="benchmark-source">SYNOPTIX OCR 4821</div>
            <div className="benchmark-arrow">OCR result →</div>
            <pre>{JSON.stringify({ text: fixture.image_ocr.recognized_text, exact_match: fixture.image_ocr.exact_match, character_error_rate: fixture.image_ocr.character_error_rate }, null, 2)}</pre>
          </>
        )}
        {active === "PDF" && (
          <>
            <div className="benchmark-source">Native PDF benchmark</div>
            <div className="benchmark-arrow">Native text →</div>
            <pre>{JSON.stringify({ text_match: fixture.native_pdf.text_match, page_sources: fixture.native_pdf.page_sources }, null, 2)}</pre>
          </>
        )}
        {active === "Chart" && (
          <>
            <div className="benchmark-source">Synthetic bar-chart fixture</div>
            <div className="benchmark-arrow">Candidate detection →</div>
            <pre>{JSON.stringify({ candidate_count: fixture.chart.candidate_count, types: fixture.chart.types, extraction_status: "uncertain", series_were_fabricated: fixture.chart.series_were_fabricated }, null, 2)}</pre>
          </>
        )}
      </div>
      <a className="subpage-cta" href="/benchmarks/results/latest.json" download>Download latest benchmark JSON</a>
    </section>
  );
}
