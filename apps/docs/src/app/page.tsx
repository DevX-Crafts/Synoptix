import Link from "next/link";
import {
  ArrowRight,
  Braces,
  FileJson,
  Github,
  LockKeyhole,
  ScanLine,
  Table2,
  Terminal,
} from "lucide-react";
import { LandingDemo } from "@/components/landing-demo";
import { BrandLogo } from "@/components/brand-logo";

const features = [
  {
    icon: ScanLine,
    title: "OCR and text",
    body: "Recognize text from images and scanned PDFs with real Tesseract OCR availability.",
    status: "Implemented",
  },
  {
    icon: Table2,
    title: "Table reconstruction",
    body: "Detect ruled grids and heuristic borderless structures with evidence and structural warnings.",
    status: "Implemented",
  },
  {
    icon: Braces,
    title: "Structured JSON",
    body: "Review normalized elements, bounding boxes, provenance and confidence in a typed result model.",
    status: "Implemented",
  },
  {
    icon: FileJson,
    title: "Real exports",
    body: "Export engine results as JSON, CSV or formula-safe XLSX.",
    status: "Implemented",
  },
];

export default function HomePage() {
  return (
    <main className="landing">
      <header className="landing-header">
        <Link className="landing-brand" href="/" aria-label="Synoptix home">
          <BrandLogo width={132} />
        </Link>
        <nav aria-label="Primary navigation">
          <Link href="/features">Features</Link>
          <Link href="/demo">Demo</Link>
          <Link href="/docs/overview">Docs</Link>
          <Link href="/showcase">Screenshots</Link>
          <Link href="/benchmarks">Benchmarks</Link>
        </nav>
        <div className="landing-header-actions">
          <Link className="icon-button" href="https://github.com/DevX-Crafts/Synoptix" aria-label="View Synoptix on GitHub">
            <Github size={17} />
          </Link>
          <Link className="landing-button" href="/docs/quickstart">Get started <ArrowRight size={14} /></Link>
        </div>
      </header>

      <section className="hero">
        <div className="hero-grid" aria-hidden="true" />
        <div className="hero-copy">
          <div className="hero-eyebrow"><span /> Open-source visual intelligence</div>
          <h1>From pixels to<br /><em>structured data.</em></h1>
          <p>
            Transform images and PDFs into evidence-linked text, tables and document structure with a
            local-first extraction engine.
          </p>
          <div className="hero-actions">
            <Link className="landing-button landing-button-primary" href="/docs/quickstart">
              Get started <ArrowRight size={15} />
            </Link>
            <Link className="landing-button" href="https://github.com/DevX-Crafts/Synoptix">
              <Github size={15} /> View on GitHub
            </Link>
          </div>
          <div className="hero-proof">
            <span><b>Local-first</b><small>Loopback engine</small></span>
            <span><b>Source-linked</b><small>Normalized evidence</small></span>
            <span><b>Open formats</b><small>JSON / CSV / XLSX</small></span>
          </div>
        </div>
        <div className="hero-product">
          <LandingDemo />
        </div>
      </section>

      <section className="trust-strip" aria-label="Supported current capabilities">
        <span>IMAGE OCR</span><i />
        <span>DIGITAL PDF TEXT</span><i />
        <span>SCANNED PDF OCR</span><i />
        <span>TABLE STRUCTURE</span><i />
        <span>REAL EXPORTS</span>
      </section>

      <section className="section" id="workflow">
        <div className="section-heading">
          <span className="section-kicker">One local pipeline</span>
          <h2>Move from source to evidence without losing context.</h2>
        </div>
        <div className="pipeline" aria-label="Extraction workflow">
          {["Upload", "Analyze", "Extract", "Verify", "Export"].map((step, index) => (
            <div className="pipeline-step" key={step}>
              <span>0{index + 1}</span>
              <b>{step}</b>
              <small>
                {[
                  "A supported image or PDF",
                  "Document layout and page regions",
                  "Text, table and structure data",
                  "Bounding boxes and provenance",
                  "JSON, CSV or XLSX",
                ][index]}
              </small>
            </div>
          ))}
        </div>
      </section>

      <section className="section feature-section">
        <div className="section-heading split-heading">
          <div>
            <span className="section-kicker">Capabilities</span>
            <h2>Built to be inspected, not blindly trusted.</h2>
          </div>
          <Link href="/features">Explore features <ArrowRight size={15} /></Link>
        </div>
        <div className="feature-grid">
          {features.map(({ icon: Icon, title, body, status }) => (
            <article className="feature-card" key={title}>
              <div className="feature-card-top"><Icon size={20} /><span>{status}</span></div>
              <h3>{title}</h3>
              <p>{body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="section code-section">
        <div className="code-copy">
          <span className="section-kicker">Developer-first</span>
          <h2>One local API. Typed, inspectable results.</h2>
          <p>
            Start the engine, upload a document and create a job using the implemented REST endpoints.
            Response shapes use normalized evidence and preserve explicit unavailable states.
          </p>
          <div className="code-actions">
            <Link className="landing-button landing-button-primary" href="/docs/reference/api">
              API reference
            </Link>
            <Link className="landing-button" href="/docs/developers/development">
              <Terminal size={14} /> Development
            </Link>
          </div>
        </div>
        <div className="code-window">
          <div className="code-tabs"><b>Terminal</b><span>Python</span></div>
          <pre><code>{`uv sync --project services/extraction-engine --extra dev
uv run --project services/extraction-engine \\
  synoptix-engine --host 127.0.0.1 --port 8000

# API
GET  /api/v1/health
GET  /api/v1/capabilities
POST /api/v1/documents
POST /api/v1/extractions
GET  /api/v1/extractions/{job_id}/result`}</code></pre>
        </div>
      </section>

      <section className="section privacy-section">
        <div className="privacy-mark"><LockKeyhole size={28} /></div>
        <div>
          <span className="section-kicker">Local boundary</span>
          <h2>Your documents stay on the configured engine.</h2>
        </div>
        <p>
          The web workspace does not process or persist document binaries. Source files and exports are
          managed by the local engine storage. Workspace preferences remain in browser local storage.
        </p>
      </section>

      <section className="section benchmark-section">
        <div className="section-heading split-heading">
          <div>
            <span className="section-kicker">Benchmarks</span>
            <h2>Measure real behavior. Publish only what ran.</h2>
          </div>
          <Link href="/benchmarks">View benchmark data <ArrowRight size={15} /></Link>
        </div>
        <div className="metric-row">
          <article><span>OCR fixture</span><b>1 / 1</b><small>exact text match</small></article>
          <article><span>Native PDF</span><b>1 / 1</b><small>verified text match</small></article>
          <article><span>Chart series</span><b>0 fabricated</b><small>uncertain status preserved</small></article>
        </div>
      </section>

      <section className="section community-section">
        <span className="section-kicker">Open source</span>
        <h2>Help make visual extraction evidence-backed.</h2>
        <p>Contribute engine extractors, interface improvements, documentation, tests or reproducible fixtures.</p>
        <div>
          <Link className="landing-button landing-button-primary" href="https://github.com/DevX-Crafts/Synoptix">
            View repository
          </Link>
          <Link className="landing-button" href="https://github.com/DevX-Crafts/Synoptix/issues">
            Open an issue
          </Link>
        </div>
      </section>

      <footer className="landing-footer">
        <div className="footer-brand">
          <Link className="landing-brand" href="/" aria-label="Synoptix home"><BrandLogo width={116} /></Link>
          <p>Visual Data Intelligence</p>
        </div>
        <div><b>Product</b><Link href="/features">Features</Link><Link href="/demo">Demo</Link><Link href="/showcase">Screenshots</Link><Link href="/downloads">Downloads</Link></div>
        <div><b>Documentation</b><Link href="/docs/quickstart">Quick start</Link><Link href="/docs/reference/api">API</Link><Link href="/docs/developers/architecture">Architecture</Link></div>
        <div><b>Project</b><Link href="/community">Community</Link><Link href="/releases">Releases</Link><Link href="/benchmarks">Benchmarks</Link></div>
        <p className="footer-bottom">© {new Date().getFullYear()} Devx-Crafts · Apache-2.0</p>
      </footer>
    </main>
  );
}
