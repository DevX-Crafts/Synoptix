import { execFile } from "node:child_process";
import { promisify } from "node:util";

const run = promisify(execFile);
const [fromRef = "", toRef = "HEAD"] = process.argv.slice(2);

if (!fromRef) {
  console.error("Usage: node scripts/release-notes.mjs <previous-tag-or-ref> [target-ref]");
  process.exitCode = 2;
} else {
  try {
    const { stdout } = await run(
      "git",
      ["log", "--no-decorate", "--pretty=format:%h%x09%s", `${fromRef}..${toRef}`],
      { maxBuffer: 1024 * 1024 },
    );
    const commits = stdout
      .split(/\r?\n/)
      .filter(Boolean)
      .map((line) => {
        const [hash, ...subject] = line.split("\t");
        return `- ${subject.join("\t")} (${hash})`;
      });
    if (commits.length === 0) {
      console.error(`No commits found between ${fromRef} and ${toRef}.`);
      process.exitCode = 1;
    } else {
      console.log(`# Release notes: ${toRef}\n\nChanges since ${fromRef}:\n\n${commits.join("\n")}`);
    }
  } catch (error) {
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  }
}
