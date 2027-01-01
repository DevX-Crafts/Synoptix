import Link from "next/link";
import { RELEASE, PLATFORM_STATUS } from "@/lib/release";
import { BrandLogo } from "@/components/brand-logo";
import { ReleaseCatalog } from "@/components/release-catalog";

export const metadata = { title: "Downloads", description: "Synoptix downloads and verified source-build paths." };

function StatusBadge({ status }: { status: string }) {
  const label = status === "source-available" ? "Source available" : "In development";
  return <span className="inline-block rounded-full border px-2 py-0.5 text-xs">{label}</span>;
}

export default function DownloadsPage() {
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/" aria-label="Synoptix home"><BrandLogo width={120} /></Link>
        <nav><Link href="/releases">Releases</Link><Link href="/docs/quickstart">Quick start</Link><Link href="/docs/installation">Installation</Link></nav>
      </header>

      <section className="subpage-hero">
        <span className="section-kicker">Release downloads</span>
        <h1>Download only what is verified.</h1>
        <p>
          Current source version: <strong>{RELEASE.tag}</strong>. Published release assets are linked directly from GitHub;
          draft releases and unbuilt platform installers are not shown as downloads.
        </p>
      </section>

      <section className="download-grid">
        {PLATFORM_STATUS.map((p) => (
          <article key={p.id}>
            <span>{p.name}</span>
            <h2>{p.status === "source-available" ? "Available from source" : "In development"}</h2>
            <p><StatusBadge status={p.status} /></p>
            <p><strong>Architectures:</strong> {p.architectures.join(", ")}</p>
            <p><strong>Formats:</strong> {p.formats.join(", ")}</p>
            <p>{p.note}</p>
            <Link href={p.id === "web" ? "/docs/quickstart" : "/docs/developers/platforms"}>
              {p.id === "web" ? "Build/run from source →" : "Platform status →"}
            </Link>
          </article>
        ))}
      </section>

      <section className="release-card" style={{ marginTop: 24 }}>
        <h2>Checksums and verification</h2>
        <p>
          Every published release must include <code>SHA256SUMS.txt</code> (or <code>checksums.sha256</code>) containing SHA-256 hashes for every binary asset.
          Do not run installers that fail checksum verification.
        </p>
        <pre><code>{`# Windows PowerShell
Get-FileHash .\\Synoptix-${RELEASE.tag}-windows-x86_64-setup.exe -Algorithm SHA256

# macOS
shasum -a 256 ./Synoptix-${RELEASE.tag}-macos-arm64.dmg

# Linux
sha256sum -c SHA256SUMS.txt`}</code></pre>
      </section>
      <ReleaseCatalog />
    </main>
  );
}
