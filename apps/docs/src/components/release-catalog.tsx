"use client";

import { useEffect, useState } from "react";

type ReleaseAsset = {
  name: string;
  size: number;
  download_count: number;
  browser_download_url: string;
};

type GitHubRelease = {
  tag_name: string;
  name: string | null;
  html_url: string;
  draft: boolean;
  prerelease: boolean;
  published_at: string | null;
  assets: ReleaseAsset[];
};

type GitHubTag = {
  name: string;
  commit: { sha: string };
};

type CatalogState = {
  releases: GitHubRelease[];
  tags: GitHubTag[];
  error: string | null;
  loading: boolean;
};

const API = "https://api.github.com/repos/DevX-Crafts/Synoptix";

async function fetchList<T>(endpoint: string): Promise<T[]> {
  const response = await fetch(`${API}/${endpoint}`, {
    headers: { Accept: "application/vnd.github+json" },
  });
  if (!response.ok) {
    throw new Error(`GitHub API ${endpoint} request failed (${response.status} ${response.statusText}).`);
  }

  const payload: unknown = await response.json();
  if (!Array.isArray(payload)) {
    throw new Error(`GitHub API ${endpoint} response was not a list.`);
  }
  return payload as T[];
}

function formatBytes(size: number): string {
  if (size < 1024 * 1024) return `${Math.round(size / 1024)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export function ReleaseCatalog() {
  const [state, setState] = useState<CatalogState>({
    releases: [],
    tags: [],
    error: null,
    loading: true,
  });

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      fetchList<GitHubRelease>("releases?per_page=100"),
      fetchList<GitHubTag>("tags?per_page=100"),
    ]).then(([releaseResult, tagResult]) => {
      if (!active) return;
      const errors = [releaseResult, tagResult]
        .filter((result): result is PromiseRejectedResult => result.status === "rejected")
        .map((result) => result.reason instanceof Error ? result.reason.message : String(result.reason));
      setState({
        releases: releaseResult.status === "fulfilled" ? releaseResult.value.filter((release) => !release.draft) : [],
        tags: tagResult.status === "fulfilled" ? tagResult.value : [],
        error: errors.length ? errors.join(" ") : null,
        loading: false,
      });
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="release-catalog" aria-live="polite">
      <section aria-labelledby="published-releases-heading">
        <div className="release-catalog-heading">
          <div>
            <h2 id="published-releases-heading">Published releases</h2>
            <p>Release entries and asset links are read from the public GitHub Releases API.</p>
          </div>
          <a href="https://github.com/DevX-Crafts/Synoptix/releases">Open GitHub Releases</a>
        </div>
        {state.loading && <p className="release-catalog-state">Loading published releases…</p>}
        {!state.loading && state.releases.length === 0 && (
          <p className="release-catalog-state">
            No public releases are currently published. Draft releases are private to the repository and do not appear here.
          </p>
        )}
        {state.releases.map((release) => (
          <article className="release-catalog-item" key={release.tag_name}>
            <div className="release-catalog-title">
              <a href={release.html_url}>{release.name || release.tag_name}</a>
              <span>{release.tag_name}</span>
              {release.prerelease && <span className="release-channel">Prerelease</span>}
            </div>
            <p>
              {release.published_at
                ? `Published ${new Date(release.published_at).toLocaleDateString()}`
                : "Publication date unavailable"}
            </p>
            {release.assets.length > 0 ? (
              <ul className="release-assets">
                {release.assets.map((asset) => (
                  <li key={asset.name}>
                    <a href={asset.browser_download_url}>{asset.name}</a>
                    <span>{formatBytes(asset.size)} · {asset.download_count.toLocaleString()} downloads</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="release-catalog-state">This release has no downloadable assets.</p>
            )}
          </article>
        ))}
      </section>

      <section aria-labelledby="repository-tags-heading">
        <div className="release-catalog-heading">
          <div>
            <h2 id="repository-tags-heading">Repository tags</h2>
            <p>Every tag returned by GitHub is listed; a tag does not necessarily have a published release.</p>
          </div>
          <a href="https://github.com/DevX-Crafts/Synoptix/tags">View all tags</a>
        </div>
        {state.loading && <p className="release-catalog-state">Loading tags…</p>}
        {!state.loading && state.tags.length === 0 && (
          <p className="release-catalog-state">No tags were returned by GitHub.</p>
        )}
        {state.tags.length > 0 && (
          <ul className="release-tags">
            {state.tags.map((tag) => (
              <li key={tag.name}>
                <a href={`https://github.com/DevX-Crafts/Synoptix/tree/${encodeURIComponent(tag.name)}`}>{tag.name}</a>
                <code>{tag.commit.sha.slice(0, 7)}</code>
              </li>
            ))}
          </ul>
        )}
        {state.error && <p className="release-catalog-error">{state.error} Use GitHub links above to view the current data.</p>}
      </section>
    </div>
  );
}
