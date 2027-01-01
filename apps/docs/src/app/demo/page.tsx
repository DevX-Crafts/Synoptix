import Link from "next/link";
import { BenchmarkDemo } from "@/components/benchmark-demo";
import { BrandLogo } from "@/components/brand-logo";

export const metadata = {
  title: "Interactive Demo",
  description: "A static, reproducible overview of verified Synoptix benchmark behavior.",
};

export default function DemoPage() {
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/" aria-label="Synoptix home"><BrandLogo width={120} /></Link>
        <nav><Link href="/docs/overview">Documentation</Link><Link href="/benchmarks">Benchmarks</Link></nav>
      </header>
      <section className="subpage-hero demo-hero">
        <span className="section-kicker">Static interactive demonstration</span>
        <h1>Inspect the verified extraction sample.</h1>
        <p>This demonstration uses the reproducible benchmark fixture and actual measured output. It does not call a backend or fabricate extraction results.</p>
      </section>
      <BenchmarkDemo />
    </main>
  );
}
