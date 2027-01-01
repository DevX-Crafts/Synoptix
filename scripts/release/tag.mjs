import { execFileSync } from "node:child_process";
import path from "node:path";
import { ROOT, assertSemver, tryRun, versionInfo } from "./lib.mjs";

const arg = process.argv.slice(2).find((a) => !a.startsWith("-"));
const yes = process.argv.includes("--yes");
if (!arg) {
  console.error("Usage: node scripts/release/tag.mjs <semver> [--yes]");
  process.exit(2);
}
const parsed = assertSemver(arg);
const info = versionInfo();
if (parsed.version !== info.version) {
  console.error(`Requested ${parsed.version} but scripts/release/version.json is ${info.version}. Run pnpm version:set ${parsed.version} first.`);
  process.exit(1);
}

// preflight
execFileSync(process.execPath, [path.join(ROOT, "scripts/release/check.mjs"), parsed.version], { cwd: ROOT, stdio: "inherit" });

const tag = parsed.tag;
const msg = `Synoptix ${tag}`;
const existing = tryRun("git", ["rev-parse", "-q", "--verify", `refs/tags/${tag}`]);
if (existing.ok) {
  console.error(`Tag ${tag} already exists locally.`);
  process.exit(1);
}

console.log("");
console.log(`Ready to create annotated tag: ${tag}`);
console.log(`Message: ${msg}`);
console.log("No tag will be pushed and no GitHub release will be published by this command.");
if (!yes) {
  console.log("Re-run with --yes to create the tag locally.");
  process.exit(0);
}

execFileSync("git", ["tag", "-a", tag, "-m", msg], { cwd: ROOT, stdio: "inherit" });
console.log(`Created local tag ${tag}.`);
console.log("Next (after explicit approval):");
console.log(`  git push origin ${tryRun("git", ["branch", "--show-current"]).out || "main"}`);
console.log(`  git push origin ${tag}`);
