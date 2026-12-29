import Link from "next/link";
import { ArrowRight, FileSearch, LockKeyhole, ScanLine } from "lucide-react";

const features = [
  {
    icon: FileSearch,
    title: "Verify every result",
    body: "Review extracted text, tables and charts against their source regions and page evidence.",
  },
  {
    icon: LockKeyhole,
    title: "Keep documents local",
    body: "Connect the workspace to a local extraction engine. Documents are not sent to a hosted service.",
  },
  {
    icon: ScanLine,
    title: "Correct before export",
    body: "Edit recognized content, inspect structured output and export only the data you need.",
  },
];

export default function DocsHomePage() {
  return (
    <main className="docs-shell">
      <header className="docs-header">
        <Link className="docs-brand" href="/">
          <span className="docs-brand-mark">S</span>
          Synoptix <span style={{ color: "var(--syn-text-muted)", fontWeight: 500 }}>Docs</span>
        </Link>
        <nav className="docs-header-actions" aria-label="Main navigation">
          <Link href="/docs/overview">Documentation</Link>
          <Link href="https://github.com/Devx-Crafts/Synoptix">GitHub</Link>
        </nav>
      </header>
      <section className="docs-hero">
        <span className="docs-eyebrow">Local-first document intelligence</span>
        <h1>See the data inside your documents.</h1>
        <p>
          Synoptix extracts text, tables and charts from images and PDFs, with evidence you can inspect and
          correct before exporting.
        </p>
        <div className="docs-hero-actions">
          <Link className="docs-button docs-button-primary" href="/docs/overview">
            Read the documentation <ArrowRight size={15} />
          </Link>
          <Link className="docs-button" href="https://github.com/Devx-Crafts/Synoptix">
            View source
          </Link>
        </div>
      </section>
      <section className="docs-feature-grid" aria-label="Product principles">
        {features.map(({ icon: Icon, title, body }) => (
          <article className="docs-feature" key={title}>
            <Icon size={19} color="var(--syn-accent)" />
            <h2>{title}</h2>
            <p>{body}</p>
          </article>
        ))}
      </section>
    </main>
  );
}
