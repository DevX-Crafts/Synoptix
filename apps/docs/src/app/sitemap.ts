import type { MetadataRoute } from "next";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = "https://devx-crafts.github.io/Synoptix";
  const routes = [
    "", "/features", "/demo", "/showcase", "/benchmarks", "/downloads", "/releases", "/community",
    "/docs/overview", "/docs/quickstart", "/docs/installation",
    "/docs/user-guide/documents", "/docs/user-guide/extraction", "/docs/user-guide/exports", "/docs/user-guide/settings",
    "/docs/reference/api", "/docs/reference/result-model", "/docs/reference/formats",
    "/docs/developers/architecture", "/docs/developers/development", "/docs/developers/platforms",
    "/docs/project/roadmap", "/docs/project/changelog", "/docs/project/faq",
    "/docs/project/releases", "/docs/benchmarks/methodology",
  ];
  return routes.map((route) => ({
    url: `${base}${route}/`,
    lastModified: new Date(),
    changeFrequency: "monthly",
    priority: route === "" ? 1 : 0.7,
  }));
}
