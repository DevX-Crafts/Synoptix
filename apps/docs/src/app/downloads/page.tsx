import Link from "next/link";
import { RELEASE, PLATFORM_STATUS, isPrerelease, releasePageUrl } from "@/lib/release";

export const metadata = { title: "Downloads", description: "Synoptix downloads and verified source-build paths." };

function StatusBadge({ status }: { status: string }) {
  const label = status === "source-available" ? "Source available" : "In development";
  return <span className="inline-block rounded-full border px-2 py-0.5 text-xs">{label}</span>;
}

export default function DownloadsPage() {
  const prerelease = isPrerelease(RELEASE.channel);
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/"><span className="brand-mark" aria-hidden="true"><span /></span><b>Synoptix</b></Link>
        <nav><Link href="/releases">Releases</Link><Link href="/docs/quickstart">Quick start</Link><Link href="/docs/installation">Installation</Link></nav>
      </header>

      <section className="subpage-hero">
        <span className="section-kicker">{prerelease ? "Prerelease source version" : "Release status"}</span>
        <h1>Download only what is verified.</h1>
        <p>
          Current source version: <strong>{RELEASE.tag}</strong>. No public desktop/mobile installer artifacts are published
          from this repository state yet. When a verified GitHub Release exists, this page will link to its real assets.
        </p>
        <p>
          <a href={RELEASE.releasesUrl}>All releases</a>
          {prerelease ? <> · <a href={releasePageUrl(RELEASE.tag)}>Planned/current tag page</a></> : <> · <a href={RELEASE.latestUrl}>Latest stable release</a></>}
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
            {p.id === "web" ? (
              <Link href="/docs/quickstart">Build/run from source →</Link>
            ) : (
              <Link href="/docs/developers/platforms">Platform status →</Link>
            )}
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
    </main>
  );
}
