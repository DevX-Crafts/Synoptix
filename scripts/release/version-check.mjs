import fs from "node:fs";
import path from "node:path";
import {
  ROOT, VERSION_FILE, assertSemver, expectedTargets, readTargetVersion, readText, rel,
  replaceOnce, versionInfo, writeText, exists,
} from "./lib.mjs";

const args = process.argv.slice(2);
const json = args.includes("--json");
const fix = args.includes("--fix"); // internal

function collect() {
  const { manifest, version, tag, channel } = versionInfo();
  const issues = [];
  if (manifest.tag !== tag) issues.push(`version.json tag is ${manifest.tag} but should be ${tag}`);
  if (manifest.channel !== channel) issues.push(`version.json channel is ${manifest.channel} but should be ${channel}`);

  const targets = expectedTargets(version);
  for (const t of targets) {
    const got = readTargetVersion(t);
    if (got.missing) issues.push(`Missing ${rel(t.file)}`);
    else if (got.value !== t.expected) issues.push(`${rel(t.file)} has version ${got.value ?? "<missing>"} but expected ${t.expected}`);
  }

  // sanity: changelog contains version heading when not prerelease? not required. But ensure README has no hardcoded wrong old version claims.
  // check release docs mention command names exist in package.json
  const pkg = JSON.parse(readText(path.join(ROOT, "package.json")));
  for (const cmd of ["version:check", "version:set", "release:check", "release:prepare", "release:tag"]) {
    if (!pkg.scripts?.[cmd]) issues.push(`package.json missing script ${cmd}`);
  }

  // docs release lib if present
  const docsRelease = path.join(ROOT, "apps/docs/src/lib/release.ts");
  if (exists(docsRelease)) {
    const text = readText(docsRelease);
    for (const [label, pattern] of [
      ["version", /version:\s*"([^"]+)"/],
      ["tag", /tag:\s*"([^"]+)"/],
      ["channel", /channel:\s*"([^"]+)"/],
    ]) {
      const m = text.match(pattern);
      if (!m) issues.push(`apps/docs/src/lib/release.ts missing ${label}`);
      else {
        const expected = label === "version" ? version : label === "tag" ? tag : channel;
        if (m[1] !== expected) issues.push(`apps/docs/src/lib/release.ts ${label} is ${m[1]} but expected ${expected}`);
      }
    }
  }

  return { ok: issues.length === 0, version, tag, channel, issues };
}

const result = collect();
if (json) {
  console.log(JSON.stringify(result, null, 2));
} else {
  if (result.ok) {
    console.log(`Version check passed: ${result.version} (${result.tag}, ${result.channel})`);
  } else {
    console.error(`Version check failed for ${result.version}:`);
    for (const issue of result.issues) console.error(`- ${issue}`);
    process.exitCode = 1;
  }
}
