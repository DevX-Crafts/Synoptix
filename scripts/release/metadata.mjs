import fs from "node:fs";
import path from "node:path";
import { VERSION_FILE, readJson, assertSemver } from "./lib.mjs";

// Prints shell-friendly metadata for workflows/scripts.
const manifest = readJson(VERSION_FILE);
const parsed = assertSemver(manifest.version);
const out = {
  version: parsed.version,
  tag: parsed.tag,
  channel: parsed.channel,
  prerelease: parsed.channel !== "stable",
  major: parsed.major,
  minor: parsed.minor,
  patch: parsed.patch,
};
for (const [k, v] of Object.entries(out)) {
  console.log(`${k}=${v}`);
}
