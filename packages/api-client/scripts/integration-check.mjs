#!/usr/bin/env node
/**
 * Real integration probe against a running Synoptix extraction engine.
 * Usage: SYNOPTIX_ENGINE_URL=http://127.0.0.1:8000 pnpm test:integration
 * No mocks, no synthetic extraction results.
 */
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const baseUrl = (process.env.SYNOPTIX_ENGINE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

async function get(path) {
  const res = await fetch(`${baseUrl}${path}`, { signal: AbortSignal.timeout(8000) });
  const text = await res.text();
  let body;
  try {
    body = JSON.parse(text);
  } catch {
    body = text;
  }
  if (!res.ok) throw new Error(`${path} -> HTTP ${res.status}: ${text.slice(0, 300)}`);
  return body;
}

async function main() {
  let health;
  try {
    health = await get("/api/v1/health");
  } catch (error) {
    console.error(`Synoptix engine unavailable at ${baseUrl}: ${error.message}`);
    process.exit(1);
  }
  console.log("health:", JSON.stringify(health));

  const capabilities = await get("/api/v1/capabilities");
  console.log("capabilities:", JSON.stringify(capabilities));
  const formats = capabilities.supported_formats ?? capabilities.formats ?? [];
  if (!Array.isArray(formats) || formats.length === 0) {
    console.error("Capabilities did not advertise any supported formats.");
    process.exit(1);
  }

  console.log(`Integration check passed against ${baseUrl}.`);
  console.log("To test a full extraction lifecycle, upload a real document through the workspace.");
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
});
