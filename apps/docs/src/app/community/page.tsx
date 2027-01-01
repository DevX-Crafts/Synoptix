import Link from "next/link";

export const metadata = { title: "Community", description: "Contribute to the Synoptix open-source project." };

export default function CommunityPage() {
  return (
    <main className="subpage">
      <header className="subpage-header">
        <Link className="landing-brand" href="/"><span className="brand-mark" aria-hidden="true"><span /></span><b>Synoptix</b></Link>
        <nav><Link href="https://github.com/Devx-Crafts/Synoptix">GitHub</Link><Link href="/docs/developers/development">Development</Link></nav>
      </header>
      <section className="subpage-hero">
        <span className="section-kicker">Open source</span>
        <h1>Contribute to evidence-backed extraction.</h1>
        <p>Use issues and pull requests for engine extractors, UI improvements, documentation, tests and reproducible fixtures.</p>
      </section>
      <section className="community-grid">
        <a href="https://github.com/Devx-Crafts/Synoptix/issues"><span>Issues</span><b>Report a bug or request work</b></a>
        <a href="https://github.com/Devx-Crafts/Synoptix/pulls"><span>Pull requests</span><b>Review proposed changes</b></a>
        <Link href="/docs/developers/development"><span>Development</span><b>Set up the local workspace</b></Link>
        <Link href="/docs/user-guide/settings"><span>Privacy</span><b>Understand local data boundaries</b></Link>
      </section>
    </main>
  );
}
