import { spawnSync } from "node:child_process";
const r = spawnSync("pnpm --filter @synoptix/web build", {
  stdio: "inherit",
  shell: true,
  env: { ...process.env, SYNOPTIX_STATIC_EXPORT: "1" },
});
process.exit(r.status ?? 1);
