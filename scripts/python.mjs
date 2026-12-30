// Runs a Python script with the same arguments, on every platform: `node scripts/python.mjs <script> [args...]`.
//
// The package.json scripts use it instead of calling `python3`, which Windows installs of Python do not
// provide (python.org's installer and virtual environments give `python`; `python3` there is at most a Store
// stub that exits with 9009). On Windows, when `python3` cannot be started, it runs `python` instead, as
// scripts/check-definitions.mjs does for evaluators.
import { spawnSync } from "node:child_process";

const args = process.argv.slice(2);
let run = spawnSync("python3", args, { stdio: "inherit" });
if (process.platform === "win32" && (run.error?.code === "ENOENT" || run.status === 9009))
  run = spawnSync("python", args, { stdio: "inherit" });
if (run.error) {
  console.error(`✗ cannot start Python: ${run.error.message}`);
  process.exit(1);
}
process.exit(run.status ?? 1);
