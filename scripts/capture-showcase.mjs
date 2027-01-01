import { spawn } from "node:child_process";
import { mkdir, mkdtemp, rename, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PLATFORM = process.env.SYNOPTIX_CAPTURE_PLATFORM ?? os.platform();
const OUTPUT = process.env.SYNOPTIX_CAPTURE_DIR;
const WEB_PORT = process.env.SYNOPTIX_WEB_PORT ?? "3000";
const BASE_URL = `http://localhost:${WEB_PORT}`;
const ENGINE_URL = "http://127.0.0.1:8000";
const DATA_DIR = process.env.SYNOPTIX_DATA_DIR ?? await mkdtemp(path.join(os.tmpdir(), "synoptix-showcase-engine-"));
const OUTPUT_DIR = OUTPUT ?? await mkdtemp(path.join(os.tmpdir(), "synoptix-showcase-media-"));
const children = [];

function spawnCommand(command, args, options) {
  const child = process.platform === "win32"
    ? spawn(process.env.ComSpec ?? "cmd.exe", ["/d", "/s", "/c", [command, ...args].join(" ")], options)
    : spawn(command, args, options);
  children.push(child);
  child.stdout?.pipe(process.stdout);
  child.stderr?.pipe(process.stderr);
  return child;
}

async function waitFor(url, child, label) {
  const deadline = Date.now() + 90_000;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error(`${label} exited with code ${child.exitCode}.`);
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      // The local service has not bound its port yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`${label} did not become ready at ${url}.`);
}

let browser;
let context;
let video;
try {
  await mkdir(OUTPUT_DIR, { recursive: true });
  const engine = spawnCommand(
    "uv",
    ["run", "--project", "services/extraction-engine", "--locked", "synoptix-engine", "--host", "127.0.0.1", "--port", "8000"],
    { cwd: ROOT, env: { ...process.env, SYNOPTIX_DATA_DIR: DATA_DIR }, stdio: ["ignore", "pipe", "pipe"] },
  );
  await waitFor(`${ENGINE_URL}/api/v1/health`, engine, "Extraction engine");

  const web = spawnCommand(
    "pnpm",
    ["--filter", "@synoptix/web", "exec", "next", "start", "-p", WEB_PORT],
    {
      cwd: ROOT,
      env: { ...process.env, NEXT_PUBLIC_SYNOPTIX_ENGINE_URL: ENGINE_URL },
      stdio: ["ignore", "pipe", "pipe"],
    },
  );
  await waitFor(BASE_URL, web, "Web workspace");

  browser = await chromium.launch({ headless: true });
  context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    recordVideo: { dir: OUTPUT_DIR, size: { width: 1440, height: 900 } },
  });
  const page = await context.newPage();
  video = page.video();
  await page.goto(BASE_URL, { waitUntil: "networkidle" });
  await page.getByText("Local engine online", { exact: true }).waitFor({ timeout: 30_000 });
  await page.getByText("Drop documents here", { exact: true }).waitFor();
  await page.screenshot({ path: path.join(OUTPUT_DIR, `${PLATFORM}.png`), fullPage: true });

  await page.getByRole("button", { name: "Extraction history" }).click();
  await page.getByRole("heading", { name: "Extraction history" }).waitFor();
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("heading", { name: "Settings" }).waitFor();
  await page.getByRole("button", { name: "Workspace" }).click();
  await page.getByText("Drop documents here", { exact: true }).waitFor();
  await page.waitForTimeout(500);

  await context.close();
  context = undefined;
  const recording = await video.path();
  await rename(recording, path.join(OUTPUT_DIR, `${PLATFORM}.webm`));
  console.log(`Saved real workspace capture for ${PLATFORM} to ${OUTPUT_DIR}.`);
} finally {
  if (context) await context.close();
  if (browser) await browser.close();
  for (const child of children) {
    if (child.exitCode === null) child.kill();
  }
  if (!process.env.SYNOPTIX_DATA_DIR) await rm(DATA_DIR, { recursive: true, force: true });
}
