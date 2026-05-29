import { spawn } from "node:child_process";
import { RESEARCHGROUP_ROOT } from "./paths";

export function runDigest(): Promise<{ output: string }> {
  return new Promise((resolve, reject) => {
    const child = spawn("uv", ["run", "daily_digest"], {
      cwd: RESEARCHGROUP_ROOT,
      env: {
        ...process.env,
        UV_PRERELEASE: "allow",
      },
    });

    let output = "";
    child.stdout.on("data", (chunk) => {
      output += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      output += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ output });
        return;
      }
      reject(new Error(output || `daily_digest exited with code ${code}`));
    });
  });
}
