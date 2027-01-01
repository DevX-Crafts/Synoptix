import fs from "node:fs";
import path from "node:path";
import {
  ROOT, assertSemver, exists, packageJsonFiles, readText, rel, run, tryRun, versionInfo,
} from "./lib.mjs";

const args = process.argv.slice(2);
const json = args.includes("--json");
const strict = !args.includes("--no-strict");
const allowDirty = args.includes("--allow-dirty");
const skipTests = args.includes("--skip-tests");
const requested = args.find((a) => !a.startsWith("-"));

const issues = [];
const warnings = [];
const info = {};

try {
  const v = versionInfo();
  info.version = v.version;
  info.tag = v.tag;
  info.channel = v.channel;
} catch (e) {
  issues.push(String(e.message || e));
}

if (requested) {
  try {
    const p = assertSemver(requested);
    if (info.version && p.version !== info.version) {
      issues.push(`Requested version ${p.version} does not match scripts/release/version.json (${info.version}). Run pnpm version:set ${p.version} first.`);
    }
  } catch (e) {
    issues.push(String(e.message || e));
  }
}

// branch
const branch = tryRun("git", ["branch", "--show-current"]);
info.branch = branch.ok ? branch.out : "";
if (!branch.ok) warnings.push(`Could not determine git branch: ${branch.out}`);
else if (strict && info.branch !== "main" && info.branch !== "master") {
  warnings.push(`Current branch is '${info.branch}' (release commits are usually created from main).`);
}

// dirty
const status = tryRun("git", ["status", "--porcelain"]);
info.dirty = status.ok ? status.out.length > 0 : null;
if (!status.ok) warnings.push(`Could not check git status: ${status.out}`);
else if (info.dirty && !allowDirty) issues.push("Working tree has uncommitted changes. Commit or stash them before preparing/tagging a release.");

// tag exists
const allowExistingTag = args.includes("--allow-existing-tag");
if (info.tag) {
  const localTag = tryRun("git", ["rev-parse", "-q", "--verify", `refs/tags/${info.tag}`]);
  const remoteTag = tryRun("git", ["ls-remote", "--tags", "origin", `refs/tags/${info.tag}`]);
  const remoteHasTag = remoteTag.ok && Boolean(remoteTag.out);
  if (localTag.ok || remoteHasTag) {
    if (allowExistingTag) {
      warnings.push(`Git tag ${info.tag} already exists (allowed by --allow-existing-tag).`);
    } else {
      if (localTag.ok) issues.push(`Git tag ${info.tag} already exists locally.`);
      if (remoteHasTag) issues.push(`Git tag ${info.tag} already exists on origin.`);
    }
  }
}

// version consistency
const versionCheck = tryRun(process.execPath, [path.join(ROOT, "scripts/release/version-check.mjs"), "--json"]);
if (versionCheck.ok) {
  try {
    const vc = JSON.parse(versionCheck.out);
    info.versionCheck = vc;
    if (!vc.ok) issues.push(...vc.issues.map((i) => `Version consistency: ${i}`));
  } catch {
    issues.push(`Could not parse version-check output: ${versionCheck.out}`);
  }
} else {
  issues.push(`Version consistency check failed: ${versionCheck.out}`);
}

// changelog entry
const changelog = path.join(ROOT, "CHANGELOG.md");
if (!exists(changelog)) warnings.push("CHANGELOG.md is missing.");
else {
  const text = readText(changelog);
  if (info.version && !text.includes(`## [${info.version}]`) && !text.includes(`## [v${info.version}]`)) {
    warnings.push(`CHANGELOG.md has no section for ${info.version}. Add release notes before tagging.`);
  }
}

// required files
for (const f of [".github/workflows/release.yml", "docs/releasing.md", "docs/versioning.md"]) {
  if (!exists(path.join(ROOT, f))) warnings.push(`Missing recommended release file: ${f}`);
}

// tests/build checks are optional in this script to keep it fast; release workflow runs them.
info.skipTests = skipTests;

const result = { ok: issues.length === 0, ...info, issues, warnings };
if (json) console.log(JSON.stringify(result, null, 2));
else {
  console.log(`Synoptix release check: ${result.ok ? "PASS" : "FAIL"}`);
  if (info.version) console.log(`Version: ${info.version} (${info.tag})`);
  if (info.branch) console.log(`Branch: ${info.branch}`);
  for (const w of warnings) console.warn(`WARN: ${w}`);
  for (const i of issues) console.error(`ERROR: ${i}`);
  if (!result.ok) process.exitCode = 1;
}

