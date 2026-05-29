import { NextResponse } from "next/server";
import { listReports, readReport } from "@/lib/reports";

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const date = searchParams.get("date");
  const file = searchParams.get("file");
  const runNumber = searchParams.get("runNumber");

  try {
    if (date && file) {
      const markdown = await readReport(
        date,
        file,
        runNumber ? Number(runNumber) : undefined,
      );
      return NextResponse.json({ date, file, runNumber, markdown });
    }

    const reports = await listReports();
    return NextResponse.json({ reports });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    return NextResponse.json({ error: message }, { status: 400 });
  }
}
