import fs from "node:fs";
import path from "node:path";
import {
  ROOT, VERSION_FILE, assertSemver, expectedTargets, readJson, readText, rel, replaceOnce,
  setTargetVersion, writeJson, writeText, exists,
} from "./lib.mjs";

const version = process.argv.slice(2).find((a) => !a.startsWith("-"));
if (!version) {
  console.error("Usage: node scripts/release/version-set.mjs <semver>");
  process.exit(2);
}
const parsed = assertSemver(version);

// update manifest
const manifest = readJson(VERSION_FILE);
manifest.version = parsed.version;
manifest.tag = parsed.tag;
manifest.channel = parsed.channel;
if (!manifest.releaseDate && parsed.channel === "stable") {
  // leave null; release workflow/prepare can set when publishing
}
writeJson(VERSION_FILE, manifest);

// update all known targets
const targets = expectedTargets(parsed.version);
for (const target of targets) {
  if (target.kind === "manifest") continue; // already written
  if (exists(target.file)) setTargetVersion(target, parsed.version);
}

// update docs release metadata file if present
const docsRelease = path.join(ROOT, "apps/docs/src/lib/release.ts");
if (exists(docsRelease)) {
  let text = readText(docsRelease);
  text = replaceOnce(text, /version:\s*"[^"]+"/, `version: "${parsed.version}"`, rel(docsRelease));
  text = replaceOnce(text, /tag:\s*"[^"]+"/, `tag: "${parsed.tag}"`, rel(docsRelease));
  text = replaceOnce(text, /channel:\s*"[^"]+"/, `channel: "${parsed.channel}"`, rel(docsRelease));
  writeText(docsRelease, text);
}

// update root README current-source-version line if present
const readme = path.join(ROOT, "README.md");
if (exists(readme)) {
  let text = readText(readme);
  // only replace explicit source version markers we own
  text = text.replace(/Current source version:\s*`?v?[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?`?/g, `Current source version: \`${parsed.tag}\``);
  writeText(readme, text);
}

// update docs downloads/releases pages labels we own
for (const file of [
  "apps/docs/src/app/releases/page.tsx",
  "apps/docs/src/app/downloads/page.tsx",
]) {
  const full = path.join(ROOT, file);
  if (!exists(full)) continue;
  let text = readText(full);
  // don't hardcode false release claims; only replace explicit version tokens in controlled markers
  text = text.replace(/const CURRENT_VERSION = "[^"]+";/g, `const CURRENT_VERSION = "${parsed.version}";`);
  text = text.replace(/const CURRENT_TAG = "[^"]+";/g, `const CURRENT_TAG = "${parsed.tag}";`);
  writeText(full, text);
}

console.log(`Set Synoptix version to ${parsed.version} (${parsed.tag})`);
console.log("Run: pnpm version:check");
