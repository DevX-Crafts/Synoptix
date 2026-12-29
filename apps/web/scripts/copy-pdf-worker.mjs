import { copyFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const workerSource = require.resolve("pdfjs-dist/build/pdf.worker.min.mjs");
const target = join(process.cwd(), "public", "pdf.worker.min.mjs");
mkdirSync(dirname(target), { recursive: true });
copyFileSync(workerSource, target);
console.log(`Copied PDF.js worker to ${target}`);
