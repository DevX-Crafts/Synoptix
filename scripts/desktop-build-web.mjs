import { spawnSync } from "node:child_process";

const cmd = process.platform === "win32" ? "pnpm.cmd" : "pnpm";
const r = spawnSync(cmd, ["--filter", "@synoptix/web", "build"], {
  stdio: "inherit",
  env: { ...process.env, SYNOPTIX_STATIC_EXPORT: "1" },
});
process.exit(r.status ?? 1);
