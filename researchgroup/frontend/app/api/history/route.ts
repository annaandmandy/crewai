import { NextResponse } from "next/server";
import { loadSelectionHistory } from "@/lib/history";

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const limit = Number(searchParams.get("limit") ?? "200");

  try {
    const history = await loadSelectionHistory(limit);
    return NextResponse.json({ history });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
