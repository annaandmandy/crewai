import path from "node:path";

export const RESEARCHGROUP_ROOT =
  process.env.RESEARCHGROUP_ROOT ||
  path.resolve(process.cwd(), "..");

export const REPORTS_DIR = path.join(RESEARCHGROUP_ROOT, "reports");

export const REPORT_FILES = [
  "research.md",
  "news.md",
  "research.zh-TW.md",
  "news.zh-TW.md",
] as const;

export type ReportFile = (typeof REPORT_FILES)[number];

export function assertReportFile(file: string): asserts file is ReportFile {
  if (!REPORT_FILES.includes(file as ReportFile)) {
    throw new Error(`Unsupported report file: ${file}`);
  }
}
