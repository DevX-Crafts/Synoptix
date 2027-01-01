export const RELEASE = {
  product: "Synoptix",
  version: "0.1.0-alpha.1",
  tag: "v0.1.0-alpha.1",
  channel: "alpha" as const,
  releaseDate: null as string | null,
  repo: "DevX-Crafts/Synoptix",
  repoUrl: "https://github.com/DevX-Crafts/Synoptix",
  releasesUrl: "https://github.com/DevX-Crafts/Synoptix/releases",
  latestUrl: "https://github.com/DevX-Crafts/Synoptix/releases/latest",
};

export type ReleaseChannel = "alpha" | "beta" | "rc" | "stable";

export function isPrerelease(channel: ReleaseChannel) {
  return channel !== "stable";
}

export function releasePageUrl(tag = RELEASE.tag) {
  return `${RELEASE.releasesUrl}/tag/${encodeURIComponent(tag)}`;
}

export function assetDownloadUrl(assetName: string, tag = RELEASE.tag) {
  return `${RELEASE.releasesUrl}/download/${encodeURIComponent(tag)}/${encodeURIComponent(assetName)}`;
}

export const PLATFORM_STATUS = [
  {
    id: "windows",
    name: "Windows",
    architectures: ["x86_64", "ARM64 (only if verified)"],
    formats: ["NSIS .exe", "MSI"],
    status: "in-development",
    note: "No verified desktop installer pipeline/artifacts in this repository state.",
  },
  {
    id: "macos",
    name: "macOS",
    architectures: ["Apple Silicon (ARM64)", "Intel (x86_64, if supported)"],
    formats: ["DMG"],
    status: "in-development",
    note: "Requires a verified Tauri desktop shell, macOS signing/notarization credentials, and real builds.",
  },
  {
    id: "linux",
    name: "Linux",
    architectures: ["x86_64", "ARM64 (only if verified)"],
    formats: ["AppImage", "DEB", "RPM (if supported)"],
    status: "in-development",
    note: "Requires a verified Tauri desktop shell and Linux packaging builds.",
  },
  {
    id: "android",
    name: "Android",
    architectures: ["Supported Android devices (ABI-specific when built)"],
    formats: ["APK (direct install)", "AAB (Play distribution)"],
    status: "in-development",
    note: "No Android app project or signed release artifacts are present.",
  },
  {
    id: "ios",
    name: "iOS",
    architectures: ["Apple devices supported by the Xcode target (when implemented)"],
    formats: ["Xcode archive / IPA via TestFlight or App Store"],
    status: "in-development",
    note: "No iOS app project or Apple distribution workflow is present.",
  },
  {
    id: "web",
    name: "Web / Docs",
    architectures: ["Static web assets"],
    formats: ["Static site build (docs)", "Source-built web workspace"],
    status: "source-available",
    note: "Web workspace and docs build from source. GitHub Pages hosts docs only; it does not run the Python extraction engine.",
  },
] as const;
