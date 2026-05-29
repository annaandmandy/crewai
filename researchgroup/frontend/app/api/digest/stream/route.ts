import { spawn } from "node:child_process";
import { NextResponse } from "next/server";
import { RESEARCHGROUP_ROOT } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const encoder = new TextEncoder();
  let child: ReturnType<typeof spawn> | null = null;

  const stream = new ReadableStream({
    start(controller) {
      const send = (event: string, data: unknown) => {
        controller.enqueue(
          encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`),
        );
      };

      send("status", { message: "Starting daily digest..." });

      child = spawn("uv", ["run", "daily_digest"], {
        cwd: RESEARCHGROUP_ROOT,
        env: {
          ...process.env,
          UV_PRERELEASE: "allow",
          PYTHONUNBUFFERED: "1",
        },
      });

      child.stdout?.on("data", (chunk) => {
        send("log", { stream: "stdout", text: chunk.toString() });
      });
      child.stderr?.on("data", (chunk) => {
        send("log", { stream: "stderr", text: chunk.toString() });
      });
      child.on("error", (error) => {
        send("error", { message: error.message });
        controller.close();
      });
      child.on("close", (code) => {
        send(code === 0 ? "done" : "error", {
          code,
          message:
            code === 0
              ? "Daily digest complete."
              : `daily_digest exited with code ${code}`,
        });
        controller.close();
      });
    },
    cancel() {
      child?.kill();
    },
  });

  return new NextResponse(stream, {
    headers: {
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "Content-Type": "text/event-stream; charset=utf-8",
      "X-Accel-Buffering": "no",
    },
  });
}
