import Link from "next/link";
import { ArrowLeft, BookOpen, FileUp, ShieldCheck, Table2 } from "lucide-react";

export const metadata = {
  title: "Guide — Synoptix",
  description: "Quick start guide for the Synoptix local extraction workspace.",
};

export default function GuidePage() {
  return (
    <div className="syn-root syn-scroll" style={{ minHeight: "100dvh", overflowY: "auto" }}>
      <header
        style={{
          borderBottom: "1px solid var(--syn-border)",
          padding: "14px 28px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10, fontWeight: 700, fontSize: 15 }}>
          <BookOpen size={17} style={{ color: "var(--syn-accent)" }} />
          Synoptix Guide
        </div>
        <Link
          href="/"
          className="syn-btn syn-btn--secondary syn-btn--sm"
          style={{ textDecoration: "none" }}
        >
          <ArrowLeft size={14} /> Back to workspace
        </Link>
      </header>

      <main style={{ maxWidth: 760, margin: "0 auto", padding: "40px 24px 80px", lineHeight: 1.7 }}>
        <div style={{ fontSize: 11, fontWeight: 650, letterSpacing: "0.08em", textTransform: "uppercase", color: "var(--syn-accent)" }}>
          Getting started
        </div>
        <h1 style={{ fontSize: 32, letterSpacing: "-0.03em", margin: "10px 0 12px" }}>
          Visual Data Intelligence, locally
        </h1>
        <p style={{ color: "var(--syn-text-secondary)", fontSize: 15, margin: 0 }}>
          Synoptix extracts text, tables and charts from images and PDFs using a local FastAPI engine.
          Every result includes bounding box evidence so you can verify, correct and export data with confidence.
        </p>

        <section style={{ marginTop: 40 }}>
          <h2 style={{ fontSize: 19, margin: "0 0 12px", display: "flex", alignItems: "center", gap: 9 }}>
            <FileUp size={17} style={{ color: "var(--syn-accent)" }} /> 1. Connect and upload
          </h2>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Start the local engine (default <code>http://127.0.0.1:8000</code>). The sidebar shows the engine
            connection state. Supported formats, file size limits, OCR languages and extraction options are
            loaded from <code>GET /api/v1/capabilities</code> — nothing is assumed.
          </p>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Drag files into the viewer or use “Choose files”. Multi-file selection, upload progress, cancel and
            retry are supported.
          </p>
        </section>

        <section style={{ marginTop: 32 }}>
          <h2 style={{ fontSize: 19, margin: "0 0 12px", display: "flex", alignItems: "center", gap: 9 }}>
            <Table2 size={17} style={{ color: "var(--syn-accent)" }} /> 2. Extract and verify
          </h2>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Open extraction controls from the toolbar to set extraction type, OCR languages, page ranges,
            preprocessing and advanced JSON options. Start extraction and track progress in real time.
          </p>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Once complete, browse Overview, Text, Tables, Charts, JSON and Evidence tabs. Click any bounding
            box in the viewer to select the matching result, or click a result row to jump to its source page.
          </p>
        </section>

        <section style={{ marginTop: 32 }}>
          <h2 style={{ fontSize: 19, margin: "0 0 12px" }}>3. Correct and export</h2>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Edit recognized text and table cells directly. Corrections flow into the JSON view and exports.
            Press <kbd>Ctrl/Cmd + E</kbd> to open the export dialog: send corrected data to{" "}
            <code>POST /api/v1/exports</code> or download JSON, CSV or Markdown locally.
          </p>
        </section>

        <section style={{ marginTop: 32 }}>
          <h2 style={{ fontSize: 19, margin: "0 0 12px", display: "flex", alignItems: "center", gap: 9 }}>
            <ShieldCheck size={17} style={{ color: "var(--syn-success)" }} /> Privacy
          </h2>
          <p style={{ color: "var(--syn-text-secondary)", fontSize: 13.5 }}>
            Synoptix has no accounts, telemetry or mandatory cloud services. Documents are uploaded only to
            the local engine address you configure. Recent document metadata, job history, edits and theme
            preferences are saved in your browser&apos;s local storage.
          </p>
        </section>

        <section style={{ marginTop: 40, borderTop: "1px solid var(--syn-border)", paddingTop: 20 }}>
          <p style={{ fontSize: 12.5, color: "var(--syn-text-muted)", margin: 0 }}>
            Full documentation, API reference and developer guides live in <code>apps/docs</code> in the
            Synoptix repository · Devx-Crafts.
          </p>
        </section>
      </main>
    </div>
  );
}
