import Link from "next/link";

export const metadata = { title: "Downloads", description: "Synoptix source-build and release status." };

export default function DownloadsPage() {
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/"><span className="brand-mark" aria-hidden="true"><span /></span><b>Synoptix</b></Link>
        <nav><Link href="/releases">Releases</Link><Link href="/docs/quickstart">Quick start</Link></nav>
      </header>
      <section className="subpage-hero">
        <span className="section-kicker">Source build available</span>
        <h1>No fake installers. Just verified build paths.</h1>
        <p>There are no claimed release artifacts or signed installers in this repository state.</p>
      </section>
      <section className="download-grid">
        <article><span>Web workspace</span><h2>Available in source</h2><p>Build locally with Next.js 16 and connect to the local Python engine.</p><Link href="/docs/quickstart">Build instructions →</Link></article>
        <article><span>Desktop</span><h2>Planned</h2><p>Tauri packaging is not yet implemented. MSI, NSIS, DMG and Linux packages require platform builds.</p><Link href="/docs/developers/platforms">Platform status →</Link></article>
        <article><span>Android / iOS</span><h2>Planned</h2><p>Native clients have no completed offline extraction or published APK/AAB/TestFlight artifacts.</p><Link href="/docs/developers/platforms">Integration status →</Link></article>
      </section>
    </main>
  );
}
