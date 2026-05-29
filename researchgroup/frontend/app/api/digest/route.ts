import { NextResponse } from "next/server";
import { runDigest } from "@/lib/digest";

export async function POST() {
  try {
    const result = await runDigest();
    return NextResponse.json(result);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
