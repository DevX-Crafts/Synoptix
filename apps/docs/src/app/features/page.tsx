import Link from "next/link";
import { ArrowRight, Braces, FileText, LockKeyhole, ScanLine, Table2 } from "lucide-react";
import { BrandLogo } from "@/components/brand-logo";

export const metadata = {
  title: "Features",
  description: "Verified Synoptix capabilities and experimental extraction behavior.",
};

export default function FeaturesPage() {
  const features = [
    ["Image OCR", "Recognize text from PNG, JPEG, TIFF, WebP and BMP uploads using local Tesseract.", "Implemented", ScanLine],
    ["Digital PDF text", "Use native PyMuPDF text extraction before OCR fallback.", "Implemented", FileText],
    ["Scanned PDF OCR", "Render PDF pages and run OCR when native text is insufficient.", "Implemented", ScanLine],
    ["Table detection", "Detect ruled grids and borderless word clusters; heuristic structures carry warnings.", "Implemented", Table2],
    ["Chart candidates", "Detect chart regions and classify families conservatively without inventing series values.", "Experimental", Braces],
    ["Local storage", "Keep uploaded sources and exports in the configured engine data directory.", "Implemented", LockKeyhole],
  ] as const;
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/" aria-label="Synoptix home"><BrandLogo width={120} /></Link>
        <nav><Link href="/docs/overview">Docs</Link><Link href="https://github.com/DevX-Crafts/Synoptix">GitHub</Link></nav>
      </header>
      <section className="subpage-hero">
        <span className="section-kicker">Verified capabilities</span>
        <h1>Extraction with evidence, not assumptions.</h1>
        <p>Synoptix reports what the engine can verify and labels uncertain structural or chart results.</p>
      </section>
      <section className="status-grid">
        {features.map(([title, body, status, Icon]) => (
          <article key={title}>
            <div><Icon size={20} /><span className={status === "Experimental" ? "status-experimental" : ""}>{status}</span></div>
            <h2>{title}</h2><p>{body}</p>
          </article>
        ))}
      </section>
      <Link className="subpage-cta" href="/demo">Open the interactive demo <ArrowRight size={15} /></Link>
    </main>
  );
}
