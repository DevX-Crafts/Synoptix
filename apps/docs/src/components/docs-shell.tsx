"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { BookOpen, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";

const groups = [
  {
    title: "Start here",
    pages: [
      { title: "Overview", slug: "overview", summary: "Product concepts and the extraction workflow" },
      { title: "Quickstart", slug: "quickstart", summary: "Install, connect the engine, and process a document" },
      { title: "Installation", slug: "installation", summary: "Source builds, verified releases, and checksum verification" },
    ],
  },
  {
    title: "User guide",
    pages: [
      { title: "Documents and uploads", slug: "user-guide/documents", summary: "Supported formats and upload behavior" },
      { title: "Extraction and review", slug: "user-guide/extraction", summary: "Configure jobs and validate evidence" },
      { title: "Corrections and exports", slug: "user-guide/exports", summary: "Edit results and export corrected data" },
      { title: "Settings and privacy", slug: "user-guide/settings", summary: "Local preferences and privacy boundaries" },
    ],
  },
  {
    title: "Reference",
    pages: [
      { title: "API client", slug: "reference/api", summary: "HTTP endpoints and typed client behavior" },
      { title: "Result model", slug: "reference/result-model", summary: "Elements, provenance and bounding boxes" },
      { title: "Supported formats", slug: "reference/formats", summary: "Verified input and output formats" },
    ],
  },
  {
    title: "Developers",
    pages: [
      { title: "Architecture", slug: "developers/architecture", summary: "Workspace packages and engine boundaries" },
      { title: "Local development", slug: "developers/development", summary: "Run checks and contribute changes" },
      { title: "Desktop and mobile", slug: "developers/platforms", summary: "Packaging and native integration status" },
    ],
  },
  {
    title: "Project",
    pages: [
      { title: "Roadmap", slug: "project/roadmap", summary: "Implemented and planned capabilities" },
      { title: "Changelog", slug: "project/changelog", summary: "Versioned source changes" },
      { title: "Versioning and releases", slug: "project/releases", summary: "Release process and version policy" },
      { title: "FAQ", slug: "project/faq", summary: "Installation and privacy questions" },
      { title: "Benchmark methodology", slug: "benchmarks/methodology", summary: "How real benchmark fixtures are run" },
    ],
  },
];

export function DocsShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const [query, setQuery] = useState("");
  const [searchIndex, setSearchIndex] = useState<Array<{ title: string; href: string; summary: string }>>([]);
  const [headings, setHeadings] = useState<Array<{ id: string; title: string }>>([]);
  const pages = useMemo(() => groups.flatMap((group) => group.pages), []);
  const matching = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return null;
    return new Set(
      pages
        .filter((page) => `${page.title} ${page.summary} ${page.slug}`.toLowerCase().includes(needle))
        .map((page) => page.slug),
    );
  }, [pages, query]);

  useEffect(() => {
    const content = document.querySelector(".docs-content");
    if (!content) return;
    const items = Array.from(content.querySelectorAll("h2, h3")).map((heading) => {
      const title = heading.textContent?.trim() ?? "";
      const baseId = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "");
      const id = baseId || "section";
      heading.id = id;
      return { id, title };
    });
    setHeadings(items);
  }, [pathname]);

  useEffect(() => {
    const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";
    fetch(`${basePath}/search-index.json`)
      .then((response) => (response.ok ? response.json() : []))
      .then((items: Array<{ title: string; href: string; summary: string }>) => setSearchIndex(items))
      .catch(() => setSearchIndex([]));
  }, []);

  const searchResults = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return [];
    return searchIndex
      .filter((item) => `${item.title} ${item.summary} ${item.href}`.toLowerCase().includes(needle))
      .slice(0, 8);
  }, [query, searchIndex]);

  return (
    <div className="docs-shell">
      <header className="docs-header">
        <Link className="docs-brand" href="/">
          <span className="docs-brand-mark">S</span>
          Synoptix <span style={{ color: "var(--syn-text-muted)", fontWeight: 500 }}>Docs</span>
        </Link>
        <nav className="docs-header-actions" aria-label="Main navigation">
          <Link href="/docs/overview">Documentation</Link>
          <Link href="https://github.com/DevX-Crafts/Synoptix">GitHub</Link>
          <button
            type="button"
            aria-label={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
            style={{ border: 0, background: "transparent", color: "inherit", cursor: "pointer" }}
          >
            {resolvedTheme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
        </nav>
      </header>
      <div className="docs-layout">
        <aside className="docs-sidebar" aria-label="Documentation navigation">
          <input
            className="docs-search"
            type="search"
            aria-label="Search documentation"
            placeholder="Search documentation…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          {query.trim() && (
            <div className="docs-search-results" aria-label="Search results">
              {searchResults.map((item) => (
                <Link href={item.href} key={item.href} onClick={() => setQuery("")}>
                  <b>{item.title}</b>
                  <small>{item.summary}</small>
                </Link>
              ))}
              {searchResults.length === 0 && <p>No matching documentation.</p>}
            </div>
          )}
          {groups.map((group) => {
            const visiblePages = matching ? group.pages.filter((page) => matching.has(page.slug)) : group.pages;
            if (!visiblePages.length) return null;
            return (
              <nav className="docs-nav-group" key={group.title} aria-label={group.title}>
                <h2 className="docs-nav-heading">{group.title}</h2>
                {visiblePages.map((page) => (
                  <Link
                    className="docs-nav-link"
                    href={`/docs/${page.slug}`}
                    key={page.slug}
                    aria-current={pathname === `/docs/${page.slug}` ? "page" : undefined}
                  >
                    {page.title}
                  </Link>
                ))}
              </nav>
            );
          })}
          {matching?.size === 0 && <p style={{ color: "var(--syn-text-muted)", fontSize: 12 }}>No matching pages.</p>}
        </aside>
        <main className="docs-main">
          <div className="docs-breadcrumb"><BookOpen size={13} style={{ verticalAlign: "middle" }} /> Synoptix documentation</div>
          <article className="docs-content">{children}</article>
        </main>
        <aside className="docs-toc" aria-label="On this page">
          {headings.length > 0 && (
            <>
              <strong style={{ color: "var(--syn-text-secondary)", fontSize: 11 }}>On this page</strong>
              {headings.map((heading) => (
                <a href={`#${heading.id}`} key={heading.id}>{heading.title}</a>
              ))}
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
