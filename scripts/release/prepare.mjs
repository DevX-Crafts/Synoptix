import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { ROOT, assertSemver, exists, readText, replaceOnce, tryRun, versionInfo, writeText } from "./lib.mjs";

const arg = process.argv.slice(2).find((a) => !a.startsWith("-"));
if (!arg) {
  console.error("Usage: node scripts/release/prepare.mjs <semver> [--no-version-set] [--allow-dirty]");
  process.exit(2);
}
const parsed = assertSemver(arg);
const noVersionSet = process.argv.includes("--no-version-set");
const allowDirty = process.argv.includes("--allow-dirty");

// guard dirty unless allow
const status = tryRun("git", ["status", "--porcelain"]);
if (status.ok && status.out && !allowDirty) {
  console.error("Working tree is not clean. Commit/stash changes first, or pass --allow-dirty if you intentionally have release-prep changes staged.");
  process.exit(1);
}

if (!noVersionSet) {
  execFileSync(process.execPath, [path.join(ROOT, "scripts/release/version-set.mjs"), parsed.version], { cwd: ROOT, stdio: "inherit" });
}

// Ensure changelog has section
const changelogPath = path.join(ROOT, "CHANGELOG.md");
if (exists(changelogPath)) {
  let text = readText(changelogPath);
  const heading = `## [${parsed.version}]`;
  if (!text.includes(heading)) {
    const today = new Date().toISOString().slice(0, 10);
    const unreleased = "## [Unreleased]";
    const block = `## [${parsed.version}] - ${today}\n\n### Added\n- _Describe verified additions._\n\n### Changed\n- _Describe verified changes._\n\n### Fixed\n- _Describe verified fixes._\n\n### Known Issues\n- _List verified limitations._\n`;
    if (text.includes(unreleased)) {
      text = replaceOnce(text, unreleased, `${unreleased}\n\n${block}`, "CHANGELOG.md Unreleased section");
    } else {
      text += `\n\n${block}`;
    }
    writeText(changelogPath, text);
    console.log(`Added CHANGELOG.md section for ${parsed.version}. Review and replace placeholders before tagging.`);
  }
}

// update version.json releaseDate only for stable? leave null for prereleases.
const v = versionInfo();
console.log("");
console.log("Release preparation complete.");
console.log(`Version: ${v.version}`);
console.log(`Tag:     ${v.tag}`);
console.log("");
console.log("Next steps (manual):");
console.log("  pnpm release:check");
console.log("  pnpm typecheck && pnpm lint && pnpm test && pnpm build");
console.log("  git status");
console.log("  git add -A");
console.log(`  git commit -m "chore(release): ${v.tag}"`);
console.log(`  pnpm release:tag -- ${v.version}`);
console.log(`  git push origin <branch>`);
console.log(`  git push origin ${v.tag}`);
console.log("");
console.log("Do NOT push the tag without explicit approval. Pushing the tag triggers .github/workflows/release.yml.");
