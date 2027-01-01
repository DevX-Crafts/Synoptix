import Link from "next/link";
import benchmark from "../../../../../benchmarks/extraction/results/latest.json";
import { BrandLogo } from "@/components/brand-logo";

export const metadata = {
  title: "Benchmarks",
  description: "Reproducible, locally measured Synoptix extraction benchmark results.",
};

export default function BenchmarksPage() {
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/" aria-label="Synoptix home"><BrandLogo width={120} /></Link>
        <nav><Link href="/docs/overview">Docs</Link><Link href="/demo">Demo</Link></nav>
      </header>
      <section className="subpage-hero">
        <span className="section-kicker">Reproducible results</span>
        <h1>Benchmarks from real local fixtures.</h1>
        <p>These results come from the repository benchmark runner. Chart values remain deliberately unclaimed.</p>
      </section>
      <section className="benchmark-table">
        <table>
          <thead><tr><th>Fixture</th><th>Measured result</th><th>Interpretation</th></tr></thead>
          <tbody>
            <tr><td>OCR image</td><td>{benchmark.fixtures.image_ocr.exact_match ? "Exact text match" : "Not exact"}</td><td>Character error rate: {benchmark.fixtures.image_ocr.character_error_rate}</td></tr>
            <tr><td>Native PDF</td><td>{benchmark.fixtures.native_pdf.text_match ? "Text match" : "No text match"}</td><td>Native extraction on the fixture page</td></tr>
            <tr><td>Chart</td><td>{benchmark.fixtures.chart.candidate_count} candidate</td><td>{benchmark.fixtures.chart.series_were_fabricated ? "Unexpected fabricated series" : "No series values fabricated"}</td></tr>
          </tbody>
        </table>
      </section>
      <section className="benchmark-meta">
        <article><span>Python</span><b>{benchmark.python}</b></article>
        <article><span>Platform</span><b>{benchmark.platform}</b></article>
        <article><span>OCR</span><b>{benchmark.ocr_available ? benchmark.ocr_languages.join(", ") : "Unavailable"}</b></article>
      </section>
      <Link className="subpage-cta" href="/benchmarks/results/latest.json" download>Download latest JSON</Link>
      <p className="subpage-note">Method: generated fixtures, real Tesseract/PyMuPDF/OpenCV processing and explicit ground truth.</p>
    </main>
  );
}
