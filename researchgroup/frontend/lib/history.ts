import { spawn } from "node:child_process";
import { RESEARCHGROUP_ROOT } from "./paths";

export type SelectionHistoryRow = {
  run_date: string;
  run_id: string;
  rank: number;
  report_type: string;
  selected_at: string;
  type: string;
  title: string;
  url: string;
  source: string;
  published_at: string;
  topic: string;
  authors: string;
  selected_count: number;
};

export function loadSelectionHistory(limit = 200): Promise<SelectionHistoryRow[]> {
  const code = `
import json
from researchgroup.storage.db import DigestDB
db = DigestDB()
try:
    rows = [dict(row) for row in db.selection_history(${Number(limit)})]
    print(json.dumps(rows, ensure_ascii=False))
finally:
    db.close()
`;

  return new Promise((resolve, reject) => {
    const child = spawn("uv", ["run", "python", "-c", code], {
      cwd: RESEARCHGROUP_ROOT,
      env: {
        ...process.env,
        UV_PRERELEASE: "allow",
      },
    });

    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) {
        reject(new Error(stderr || `history query exited with code ${code}`));
        return;
      }
      resolve(JSON.parse(stdout || "[]"));
    });
  });
}
