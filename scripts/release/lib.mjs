import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

export const ROOT = process.cwd();
export const VERSION_FILE = path.join(ROOT, "scripts", "release", "version.json");
export const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-(alpha|beta|rc)\.(0|[1-9]\d*))?$/;

export function readJson(file) {
  const text = fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "");
  return JSON.parse(text);
}
export function writeJson(file, value) {
  fs.writeFileSync(file, JSON.stringify(value, null, 2) + "\n", "utf8");
}
export function readText(file) {
  return fs.readFileSync(file, "utf8");
}
export function writeText(file, value) {
  fs.writeFileSync(file, value, "utf8");
}
export function exists(file) {
  return fs.existsSync(file);
}
export function rel(file) {
  return path.relative(ROOT, file).replaceAll("\\", "/");
}

export function parseSemver(version) {
  const m = SEMVER_RE.exec(version);
  if (!m) return null;
  return {
    version,
    major: Number(m[1]),
    minor: Number(m[2]),
    patch: Number(m[3]),
    prerelease: m[4] ? { kind: m[4], n: Number(m[5]) } : null,
    channel: m[4] ?? "stable",
    tag: `v${version}`,
  };
}

export function assertSemver(version) {
  const parsed = parseSemver(version);
  if (!parsed) {
    throw new Error(`Invalid SemVer: ${version}. Expected MAJOR.MINOR.PATCH or -alpha.N/-beta.N/-rc.N`);
  }
  return parsed;
}

export function versionInfo() {
  const manifest = readJson(VERSION_FILE);
  const parsed = assertSemver(String(manifest.version));
  return { manifest, ...parsed };
}

export function run(cmd, args, options = {}) {
  return execFileSync(cmd, args, { cwd: ROOT, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], ...options }).trim();
}

export function tryRun(cmd, args, options = {}) {
  try {
    return { ok: true, out: run(cmd, args, options) };
  } catch (error) {
    const out = [error.stdout, error.stderr, error.message].filter(Boolean).join("\n").trim();
    return { ok: false, out };
  }
}

export function replaceOnce(content, pattern, replacement, label) {
  if (!pattern.test(content)) throw new Error(`Could not update ${label}: pattern not found`);
  const next = content.replace(pattern, replacement);
  if (next === content) throw new Error(`No change made for ${label}`);
  return next;
}

export function packageJsonFiles() {
  const files = [
    "package.json",
    "apps/web/package.json",
    "apps/docs/package.json",
    "packages/api-client/package.json",
    "packages/config/package.json",
    "packages/types/package.json",
    "packages/ui/package.json",
  ].map((f) => path.join(ROOT, f));
  // include any future workspace package manifests except node_modules
  for (const dir of ["apps", "packages"]) {
    const base = path.join(ROOT, dir);
    if (!exists(base)) continue;
    for (const entry of fs.readdirSync(base, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue;
      const pkg = path.join(base, entry.name, "package.json");
      if (exists(pkg) && !files.includes(pkg)) files.push(pkg);
    }
  }
  return files.filter(exists).sort();
}

export function expectedTargets(version) {
  const v = version;
  const targets = [];
  for (const file of packageJsonFiles()) targets.push({ file, kind: "json-version", expected: v });
  targets.push({ file: path.join(ROOT, "services/extraction-engine/pyproject.toml"), kind: "pyproject", expected: v });
  targets.push({ file: path.join(ROOT, "services/extraction-engine/src/synoptix_engine/__init__.py"), kind: "python-init", expected: v });
  targets.push({ file: path.join(ROOT, "scripts/release/version.json"), kind: "manifest", expected: v });
  // docs/changelog/readme contain release labels but not authoritative package versions; checked separately where safe.
  return targets;
}

export function readTargetVersion(target) {
  if (!exists(target.file)) return { missing: true, value: null };
  const text = readText(target.file);
  if (target.kind === "json-version") {
    const json = JSON.parse(text);
    return { missing: false, value: json.version ?? null };
  }
  if (target.kind === "manifest") {
    const json = JSON.parse(text);
    return { missing: false, value: json.version ?? null };
  }
  if (target.kind === "pyproject") {
    const m = text.match(/^version\s*=\s*"([^"]+)"/m);
    return { missing: false, value: m?.[1] ?? null };
  }
  if (target.kind === "python-init") {
    const m = text.match(/^ENGINE_VERSION\s*=\s*"([^"]+)"/m);
    return { missing: false, value: m?.[1] ?? null };
  }
  return { missing: false, value: null };
}

export function setTargetVersion(target, version) {
  if (!exists(target.file)) throw new Error(`Missing version target: ${rel(target.file)}`);
  if (target.kind === "json-version") {
    const json = readJson(target.file);
    json.version = version;
    writeJson(target.file, json);
    return;
  }
  if (target.kind === "manifest") {
    const json = readJson(target.file);
    json.version = version;
    json.tag = `v${version}`;
    const parsed = assertSemver(version);
    json.channel = parsed.channel;
    writeJson(target.file, json);
    return;
  }
  if (target.kind === "pyproject") {
    const text = readText(target.file);
    writeText(target.file, replaceOnce(text, /^version\s*=\s*"([^"]+)"/m, `version = "${version}"`, rel(target.file)));
    return;
  }
  if (target.kind === "python-init") {
    const text = readText(target.file);
    writeText(target.file, replaceOnce(text, /^ENGINE_VERSION\s*=\s*"([^"]+)"/m, `ENGINE_VERSION = "${version}"`, rel(target.file)));
    return;
  }
  throw new Error(`Unknown target kind: ${target.kind}`);
}

