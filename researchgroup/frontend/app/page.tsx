"use client";

import { CopilotSidebar } from "@copilotkit/react-ui";
import {
  Bot,
  CalendarDays,
  Database,
  FileText,
  Languages,
  Newspaper,
  RefreshCw,
  ScrollText,
  Terminal,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";

type ReportSummary = {
  date: string;
  runId: string;
  runNumber: number;
  legacy: boolean;
  files: string[];
};

type SelectionHistoryRow = {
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

const FILE_LABELS: Record<string, string> = {
  "research.md": "Research",
  "news.md": "News",
  "research.zh-TW.md": "Research zh-TW",
  "news.zh-TW.md": "News zh-TW",
};

const FILE_ICONS: Record<string, React.ReactNode> = {
  "research.md": <ScrollText size={16} />,
  "news.md": <Newspaper size={16} />,
  "research.zh-TW.md": <Languages size={16} />,
  "news.zh-TW.md": <Languages size={16} />,
};

export default function Page() {
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [selectedDate, setSelectedDate] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");
  const [selectedFile, setSelectedFile] = useState("research.md");
  const [markdown, setMarkdown] = useState("");
  const [history, setHistory] = useState<SelectionHistoryRow[]>([]);
  const [activeView, setActiveView] = useState<"reports" | "library">("reports");
  const [libraryFilter, setLibraryFilter] = useState<"all" | "research" | "news">("all");
  const [librarySearch, setLibrarySearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("");
  const [runLog, setRunLog] = useState("");

  const selectedReport = useMemo(
    () => reports.find((report) => report.runId === selectedRunId),
    [reports, selectedRunId],
  );

  const libraryStats = useMemo(() => {
    const unique = new Set(history.map((item) => item.url || item.title));
    return {
      total: unique.size,
      papers: history.filter((item) => item.report_type === "research").length,
      news: history.filter((item) => item.report_type === "news").length,
      runs: new Set(history.map((item) => item.run_id)).size,
    };
  }, [history]);

  const filteredHistory = useMemo(() => {
    const query = librarySearch.trim().toLowerCase();
    return history.filter((item) => {
      const typeMatches = libraryFilter === "all" || item.report_type === libraryFilter;
      const queryMatches =
        !query ||
        [item.title, item.topic, item.source, item.authors, item.run_id]
          .join(" ")
          .toLowerCase()
          .includes(query);
      return typeMatches && queryMatches;
    });
  }, [history, libraryFilter, librarySearch]);

  async function loadReports() {
    setLoading(true);
    const response = await fetch("/api/reports");
    const payload = await response.json();
    const nextReports: ReportSummary[] = payload.reports ?? [];
    setReports(nextReports);

    if (nextReports.length > 0) {
      const nextReport =
        nextReports.find((report) => report.runId === selectedRunId) ?? nextReports[0];
      const nextFiles = nextReport.files;
      setSelectedDate(nextReport.date);
      setSelectedRunId(nextReport.runId);
      if (!nextFiles.includes(selectedFile)) {
        setSelectedFile(nextFiles[0] ?? "research.md");
      }
    }
    setLoading(false);
  }

  async function loadHistory() {
    const response = await fetch("/api/history?limit=200");
    const payload = await response.json();
    setHistory(payload.history ?? []);
  }

  async function loadReport(report: ReportSummary | undefined, file: string) {
    if (!report || !file) {
      setMarkdown("");
      return;
    }
    const response = await fetch(
      `/api/reports?date=${encodeURIComponent(report.date)}&runNumber=${report.runNumber}&file=${encodeURIComponent(file)}`,
    );
    const payload = await response.json();
    setMarkdown(payload.markdown ?? "");
  }

  async function runDigest() {
    setRunning(true);
    setRunLog("");
    setStatus("Running daily digest...");
    const events = new EventSource("/api/digest/stream");

    events.addEventListener("status", (event) => {
      const payload = JSON.parse(event.data);
      setStatus(payload.message ?? "Running daily digest...");
    });

    events.addEventListener("log", (event) => {
      const payload = JSON.parse(event.data);
      setRunLog((current) => `${current}${payload.text ?? ""}`);
    });

    events.addEventListener("done", async (event) => {
      const payload = JSON.parse(event.data);
      setStatus(payload.message ?? "Daily digest complete.");
      events.close();
      await loadReports();
      await loadHistory();
      setRunning(false);
    });

    events.addEventListener("error", (event) => {
      const messageEvent = event as MessageEvent<string>;
      if (messageEvent.data) {
        const payload = JSON.parse(messageEvent.data);
        setStatus(payload.message ?? "Daily digest failed.");
      } else {
        setStatus("Daily digest connection failed.");
      }
      events.close();
      setRunning(false);
    });
  }

  useEffect(() => {
    loadReports();
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadReport(selectedReport, selectedFile);
  }, [selectedReport, selectedFile]);

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <Bot size={20} />
          </div>
          <div>
            <h1 className="brand-title">Researchgroup</h1>
            <div className="brand-subtitle">LLM daily digest</div>
          </div>
        </div>

        <div className="control-group">
          <div className="label">View</div>
          <div className="segmented">
            <button
              className={activeView === "reports" ? "active" : ""}
              onClick={() => setActiveView("reports")}
              type="button"
            >
              <FileText size={15} />
              Reports
            </button>
            <button
              className={activeView === "library" ? "active" : ""}
              onClick={() => setActiveView("library")}
              type="button"
            >
              <Database size={15} />
              Library
            </button>
          </div>
        </div>

        <div className="control-group">
          <label className="label" htmlFor="report-run">
            Run
          </label>
          <select
            id="report-run"
            className="select"
            value={selectedRunId}
            onChange={(event) => {
              const report = reports.find((item) => item.runId === event.target.value);
              if (!report) {
                return;
              }
              setSelectedRunId(report.runId);
              setSelectedDate(report.date);
              if (!report.files.includes(selectedFile)) {
                setSelectedFile(report.files[0] ?? "research.md");
              }
            }}
          >
            {reports.map((report) => (
              <option key={report.runId} value={report.runId}>
                {report.runId}
              </option>
            ))}
          </select>
        </div>

        <div className="control-group">
          <div className="label">Reports</div>
          <div className="file-list">
            {(selectedReport?.files ?? []).map((file) => (
              <button
                className={`file-button ${file === selectedFile ? "active" : ""}`}
                key={file}
                onClick={() => setSelectedFile(file)}
                type="button"
              >
                {FILE_ICONS[file] ?? <FileText size={16} />}
                <span>{FILE_LABELS[file] ?? file}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="control-group">
          <button
            className="button button-primary"
            disabled={running}
            onClick={runDigest}
            type="button"
          >
            <RefreshCw size={16} />
            <span>{running ? "Running" : "Run Digest"}</span>
          </button>
          {status ? <div className="status">{status}</div> : null}
        </div>

        <div className="control-group">
          <div className="label">
            <Terminal size={13} /> Run Log
          </div>
          <pre className="run-log">
            {runLog || "Run output will appear here when you start the digest."}
          </pre>
        </div>
      </aside>

      <section className="main">
        <header className="topbar">
          {activeView === "reports" ? (
            <div className="title-block">
              <h2 className="page-title">{FILE_LABELS[selectedFile] ?? "Report"}</h2>
              <div className="meta">
                <CalendarDays size={14} /> {selectedRunId || "No report selected"}
              </div>
            </div>
          ) : (
            <div className="title-block">
              <h2 className="page-title">Library</h2>
              <div className="meta">
                <Database size={14} /> All included papers, news, and tools
              </div>
            </div>
          )}
          <div className="top-actions">
            <CopilotSidebar
              defaultOpen={false}
              labels={{
                title: "Digest Copilot",
                initial: "Ask me to summarize a report, compare research and news, or find source links.",
                placeholder: "Ask about today's LLM digest...",
              }}
            />
          </div>
        </header>

        <div className="content-wrap">
          {activeView === "reports" ? (
            <article className="report-surface">
              {loading ? (
                <div className="empty-state">Loading reports...</div>
              ) : markdown ? (
                <div className="markdown">
                  <ReactMarkdown>{markdown}</ReactMarkdown>
                </div>
              ) : (
                <div className="empty-state">
                  <div>
                    <p>No report found.</p>
                    <p>Run the daily digest to generate reports.</p>
                  </div>
                </div>
              )}
            </article>
          ) : (
            <section className="library-surface">
              <div className="stats-grid">
                <div>
                  <strong>{libraryStats.total}</strong>
                  <span>Unique items</span>
                </div>
                <div>
                  <strong>{libraryStats.papers}</strong>
                  <span>Paper selections</span>
                </div>
                <div>
                  <strong>{libraryStats.news}</strong>
                  <span>News/tool selections</span>
                </div>
                <div>
                  <strong>{libraryStats.runs}</strong>
                  <span>Runs</span>
                </div>
              </div>

              <div className="library-controls">
                <div className="segmented compact">
                  {(["all", "research", "news"] as const).map((filter) => (
                    <button
                      className={libraryFilter === filter ? "active" : ""}
                      key={filter}
                      onClick={() => setLibraryFilter(filter)}
                      type="button"
                    >
                      {filter}
                    </button>
                  ))}
                </div>
                <input
                  className="search-input"
                  onChange={(event) => setLibrarySearch(event.target.value)}
                  placeholder="Search title, topic, source, author, run..."
                  value={librarySearch}
                />
              </div>

              <HistoryTable history={filteredHistory} />
            </section>
          )}
        </div>
      </section>
    </main>
  );
}

function HistoryTable({ history }: { history: SelectionHistoryRow[] }) {
  return (
    <div className="history-table-wrap">
      <table className="history-table">
        <thead>
          <tr>
            <th>Run</th>
            <th>Type</th>
            <th>Topic</th>
            <th>Title</th>
            <th>Source</th>
            <th>Published</th>
            <th>Times</th>
          </tr>
        </thead>
        <tbody>
          {history.map((item) => (
            <tr key={`${item.run_id}-${item.report_type}-${item.rank}-${item.url}`}>
              <td>{item.run_id}</td>
              <td>{item.report_type}</td>
              <td>{item.topic || "uncategorized"}</td>
              <td>
                <a href={item.url} target="_blank" rel="noreferrer">
                  {item.title}
                </a>
              </td>
              <td>{item.source}</td>
              <td>{item.published_at || "unknown"}</td>
              <td>{item.selected_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
