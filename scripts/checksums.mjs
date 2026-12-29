import { createHash } from "node:crypto";
import { createReadStream, createWriteStream } from "node:fs";
import { readdir, stat } from "node:fs/promises";
import path from "node:path";
import { pipeline } from "node:stream/promises";

async function listFiles(target) {
  const info = await stat(target);
  if (info.isFile()) return [target];
  if (!info.isDirectory()) throw new Error(`Not a regular file or directory: ${target}`);
  const entries = await readdir(target, { withFileTypes: true });
  const nested = await Promise.all(entries.map((entry) => listFiles(path.join(target, entry.name))));
  return nested.flat();
}

async function checksum(file) {
  const hash = createHash("sha256");
  await pipeline(createReadStream(file), hash);
  return hash.digest("hex");
}

const inputs = process.argv.slice(2).map((input) => path.resolve(input));
if (inputs.length === 0) {
  console.error("Usage: node scripts/checksums.mjs <file-or-directory> [...]");
  process.exitCode = 2;
} else {
  try {
    const files = [...new Set((await Promise.all(inputs.map(listFiles))).flat())]
      .filter((file) => path.basename(file) !== "SHA256SUMS")
      .sort((a, b) => a.localeCompare(b));
    if (files.length === 0) throw new Error("No files found to checksum.");
    const rows = [];
    for (const file of files) {
      rows.push(`${await checksum(file)}  ${path.relative(process.cwd(), file).replaceAll("\\", "/")}`);
    }
    const output = path.join(path.dirname(files[0]), "SHA256SUMS");
    await pipeline(
      (await import("node:stream")).Readable.from(`${rows.join("\n")}\n`),
      createWriteStream(output, { encoding: "utf8" }),
    );
    console.log(`Wrote ${rows.length} SHA-256 checksums to ${output}`);
  } catch (error) {
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  }
}
