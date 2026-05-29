import {
  CopilotRuntime,
  copilotRuntimeNextJSAppRouterEndpoint,
} from "@copilotkit/runtime";
import { BuiltInAgent, defineTool } from "@copilotkit/runtime/v2";
import { NextRequest } from "next/server";
import { z } from "zod";
import { runDigest } from "@/lib/digest";
import { loadSelectionHistory } from "@/lib/history";
import { listReports, readReport } from "@/lib/reports";
import { fetchUrlText, searchGitHub, searchPapers } from "@/lib/web-tools";

const listDailyReports = defineTool({
  name: "listDailyReports",
  description: "List available daily LLM digest report dates and files.",
  parameters: z.object({}),
  execute: async () => {
    return { reports: await listReports() };
  },
});

const readDailyReport = defineTool({
  name: "readDailyReport",
  description:
    "Read one generated daily digest report. Use this before answering questions about a specific report.",
  parameters: z.object({
    date: z.string().describe("Report date in YYYY-MM-DD format."),
    file: z
      .enum(["research.md", "news.md", "research.zh-TW.md", "news.zh-TW.md"])
      .describe("Report file to read."),
    runNumber: z.number().optional().describe("Run number for that date, such as 1 or 2."),
  }),
  execute: async ({ date, file, runNumber }) => {
    return { date, file, runNumber, markdown: await readReport(date, file, runNumber) };
  },
});

const runDailyDigest = defineTool({
  name: "runDailyDigest",
  description:
    "Run the CrewAI daily digest workflow to generate today's research, news, and Traditional Chinese translated reports.",
  parameters: z.object({}),
  execute: async () => {
    return await runDigest();
  },
});

const searchPapersTool = defineTool({
  name: "searchPapers",
  description:
    "Search external paper indexes for papers by title, topic, author, or project name. Use for questions like finding a specific paper.",
  parameters: z.object({
    query: z.string().describe("Paper search query, such as 'Docling IBM paper'."),
  }),
  execute: async ({ query }) => {
    return { results: await searchPapers(query) };
  },
});

const searchGitHubTool = defineTool({
  name: "searchGitHub",
  description:
    "Search GitHub repositories for open-source LLM tools, projects, and code references.",
  parameters: z.object({
    query: z.string().describe("GitHub repository search query."),
  }),
  execute: async ({ query }) => {
    return { results: await searchGitHub(query) };
  },
});

const fetchUrlTool = defineTool({
  name: "fetchUrl",
  description:
    "Fetch readable text from a public URL. Use after search when the user asks to inspect or summarize a source.",
  parameters: z.object({
    url: z.string().url().describe("Public http or https URL to fetch."),
  }),
  execute: async ({ url }) => {
    return { url, text: await fetchUrlText(url) };
  },
});

const listSelectionHistory = defineTool({
  name: "listSelectionHistory",
  description:
    "List papers/news/tools that have already been included in previous digest runs. Use this to avoid duplicates.",
  parameters: z.object({
    limit: z.number().optional().describe("Maximum number of rows to return."),
  }),
  execute: async ({ limit }) => {
    return { history: await loadSelectionHistory(limit ?? 100) };
  },
});

const builtInAgent = new BuiltInAgent({
  model: process.env.COPILOTKIT_MODEL || "openai/gpt-4o-mini",
  prompt:
    "You are a research copilot for LLM papers, tools, and daily digest reports. When the user asks to find a paper, use searchPapers first and return title, URL, authors/date if available, and a short explanation. When search results contain curated or official sources, cite those first. Do not say you cannot browse unless the relevant tool fails.",
  tools: [
    listDailyReports,
    readDailyReport,
    runDailyDigest,
    searchPapersTool,
    searchGitHubTool,
    fetchUrlTool,
    listSelectionHistory,
  ],
  maxSteps: 5,
});

const runtime = new CopilotRuntime({
  agents: { default: builtInAgent },
});

async function handleCopilotKitRequest(req: NextRequest) {
  const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
    runtime,
    endpoint: "/api/copilotkit",
  });

  return handleRequest(req);
}

export const GET = handleCopilotKitRequest;
export const POST = handleCopilotKitRequest;
