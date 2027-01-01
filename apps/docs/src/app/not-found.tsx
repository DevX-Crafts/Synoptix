import Link from "next/link";

export default function NotFound() {
  return (
    <main className="subpage" style={{ display: "grid", placeItems: "center", textAlign: "center", padding: "80px 24px" }}>
      <div>
        <span className="section-kicker">404</span>
        <h1 style={{ fontSize: "64px", margin: "18px 0" }}>Page not found</h1>
        <Link className="subpage-cta" style={{ margin: "24px auto 0" }} href="/">Return home</Link>
      </div>
    </main>
  );
}
