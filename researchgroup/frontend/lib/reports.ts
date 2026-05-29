import fs from "node:fs/promises";
import path from "node:path";
import { REPORT_FILES, REPORTS_DIR, ReportFile, assertReportFile } from "./paths";

export type ReportSummary = {
  date: string;
  runId: string;
  runNumber: number;
  legacy: boolean;
  files: string[];
};

export async function listReports(): Promise<ReportSummary[]> {
  try {
    const entries = await fs.readdir(REPORTS_DIR, { withFileTypes: true });
    const dates = entries
      .filter((entry) => entry.isDirectory() && /^\d{4}-\d{2}-\d{2}$/.test(entry.name))
      .map((entry) => entry.name)
      .sort()
      .reverse();

    const reports = await Promise.all(dates.map(listDateRuns));
    return reports.flat().sort((a, b) => b.runId.localeCompare(a.runId));
  } catch {
    return [];
  }
}

async function listDateRuns(date: string): Promise<ReportSummary[]> {
  const dateDir = path.join(REPORTS_DIR, date);
  const entries = await fs.readdir(dateDir, { withFileTypes: true });
  const reports: ReportSummary[] = [];

  const legacyFiles = await existingReportFiles(date);
  if (legacyFiles.length > 0) {
    reports.push({
      date,
      runId: `${date}-1`,
      runNumber: 1,
      legacy: true,
      files: legacyFiles,
    });
  }

  const runDirs = entries
    .filter((entry) => entry.isDirectory() && /^\d+$/.test(entry.name))
    .map((entry) => Number(entry.name))
    .filter((runNumber) => runNumber !== 1 || legacyFiles.length === 0)
    .sort((a, b) => b - a);

  for (const runNumber of runDirs) {
    const files = await existingReportFiles(date, runNumber);
    if (files.length > 0) {
      reports.push({
        date,
        runId: `${date}-${runNumber}`,
        runNumber,
        legacy: false,
        files,
      });
    }
  }

  return reports;
}

export async function existingReportFiles(
  date: string,
  runNumber?: number,
): Promise<string[]> {
  const files = await Promise.all(
    REPORT_FILES.map(async (file) => {
      const filePath = reportPath(date, file, runNumber);
      try {
        await fs.access(filePath);
        return file;
      } catch {
        return null;
      }
    }),
  );

  return files.filter((file): file is ReportFile => Boolean(file));
}

export async function readReport(
  date: string,
  file: string,
  runNumber?: number,
): Promise<string> {
  validateDate(date);
  assertReportFile(file);
  const primaryPath = reportPath(date, file, runNumber);
  try {
    return await fs.readFile(primaryPath, "utf-8");
  } catch (error) {
    if (runNumber === 1) {
      return fs.readFile(reportPath(date, file), "utf-8");
    }
    throw error;
  }
}

export function reportPath(date: string, file: string, runNumber?: number): string {
  validateDate(date);
  assertReportFile(file);
  if (runNumber) {
    return path.join(REPORTS_DIR, date, String(runNumber), file);
  }
  return path.join(REPORTS_DIR, date, file);
}

function validateDate(date: string): void {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    throw new Error(`Invalid report date: ${date}`);
  }
}
