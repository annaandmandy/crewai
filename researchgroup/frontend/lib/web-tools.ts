type SearchResult = {
  title: string;
  url: string;
  source: string;
  authors?: string;
  publishedAt?: string;
  summary?: string;
};

type SemanticScholarPaper = {
  title?: string;
  url?: string;
  abstract?: string;
  year?: number;
  authors?: Array<{ name?: string }>;
  externalIds?: {
    ArXiv?: string;
    DOI?: string;
  };
};

const CURATED_PAPER_RESULTS: Record<string, SearchResult[]> = {
  docling: [
    {
      title: "Docling Technical Report",
      url: "https://arxiv.org/abs/2408.09869",
      source: "Curated/arXiv",
      authors:
        "Christoph Auer, Maxim Lysak, Ahmed Nassar, Michele Dolfi, Nikos Livathinos, Panos Vagenas, Cesar Berrospi Ramis, Matteo Omenetti, Fabian Lindlbauer, Kasper Dinkla, Valery Weber, Lucas Morin, Ingmar Meijer, Viktor Kuropiatnyk, Peter Staar",
      publishedAt: "2024-08-19",
      summary:
        "Technical report introducing Docling, an MIT-licensed open-source package for PDF document conversion using layout analysis and table structure recognition models.",
    },
    {
      title: "Docling: An Efficient Open-Source Toolkit for AI-driven Document Conversion",
      url: "https://arxiv.org/abs/2501.17887",
      source: "Curated/arXiv",
      publishedAt: "2025-02-25",
      summary:
        "Paper describing Docling as an open-source toolkit for converting popular document formats into a unified structured representation, with integrations across LLM application frameworks.",
    },
    {
      title: "Docling papers page",
      url: "https://www.docling.ai/papers/",
      source: "Docling official site",
      summary:
        "Official Docling papers index with links to arXiv, Scholar, citations, and related Docling-family papers.",
    },
  ],
};

export async function searchPapers(query: string): Promise<SearchResult[]> {
  const expandedQueries = expandPaperQueries(query);
  const searches = expandedQueries.flatMap((expandedQuery) => [
    searchSemanticScholar(expandedQuery),
    searchArxiv(expandedQuery),
  ]);
  const settled = await Promise.allSettled(searches);

  const results = [
    ...curatedPaperResults(query),
    ...settled.flatMap((result) => (result.status === "fulfilled" ? result.value : [])),
  ];

  return dedupeResults(results).slice(0, 10);
}

export async function searchGitHub(query: string): Promise<SearchResult[]> {
  const params = new URLSearchParams({
    q: query,
    sort: "stars",
    order: "desc",
    per_page: "8",
  });
  const response = await fetch(`https://api.github.com/search/repositories?${params}`, {
    headers: {
      Accept: "application/vnd.github+json",
      "User-Agent": "researchgroup-ag-ui",
      ...(process.env.GITHUB_TOKEN
        ? { Authorization: `Bearer ${process.env.GITHUB_TOKEN}` }
        : {}),
    },
  });

  if (!response.ok) {
    throw new Error(`GitHub search failed: ${response.status} ${response.statusText}`);
  }

  const payload = await response.json();
  return (payload.items ?? []).map((repo: any) => ({
    title: `${repo.full_name}: ${repo.description ?? "No description"}`,
    url: repo.html_url,
    source: "GitHub",
    authors: repo.owner?.login,
    publishedAt: repo.pushed_at,
    summary: `Stars: ${repo.stargazers_count ?? 0}. Language: ${repo.language ?? "unknown"}.`,
  }));
}

export async function fetchUrlText(url: string): Promise<string> {
  const parsed = new URL(url);
  if (!["http:", "https:"].includes(parsed.protocol)) {
    throw new Error("Only http and https URLs are supported.");
  }

  const response = await fetch(parsed, {
    headers: {
      "User-Agent": "researchgroup-ag-ui",
      Accept: "text/html,text/plain,application/pdf;q=0.7,*/*;q=0.5",
    },
  });
  if (!response.ok) {
    throw new Error(`URL fetch failed: ${response.status} ${response.statusText}`);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/pdf")) {
    return `PDF URL fetched successfully, but PDF text extraction is not implemented yet: ${url}`;
  }

  const text = await response.text();
  return stripHtml(text).slice(0, 12000);
}

async function searchSemanticScholar(query: string): Promise<SearchResult[]> {
  const params = new URLSearchParams({
    query,
    limit: "8",
    fields: "title,url,abstract,year,authors,externalIds",
  });
  const response = await fetch(
    `https://api.semanticscholar.org/graph/v1/paper/search?${params}`,
    {
      headers: {
        "User-Agent": "researchgroup-ag-ui",
        ...(process.env.SEMANTIC_SCHOLAR_API_KEY
          ? { "x-api-key": process.env.SEMANTIC_SCHOLAR_API_KEY }
          : {}),
      },
    },
  );

  if (!response.ok) {
    throw new Error(
      `Semantic Scholar search failed: ${response.status} ${response.statusText}`,
    );
  }

  const payload = await response.json();
  return (payload.data ?? []).map((paper: SemanticScholarPaper) => {
    const arxivId = paper.externalIds?.ArXiv;
    return {
      title: paper.title ?? "Untitled paper",
      url: paper.url ?? (arxivId ? `https://arxiv.org/abs/${arxivId}` : ""),
      source: "Semantic Scholar",
      authors: (paper.authors ?? []).map((author) => author.name).filter(Boolean).join(", "),
      publishedAt: paper.year ? String(paper.year) : undefined,
      summary: paper.abstract ?? undefined,
    };
  });
}

async function searchArxiv(query: string): Promise<SearchResult[]> {
  const params = new URLSearchParams({
    search_query: `all:${query}`,
    start: "0",
    max_results: "8",
    sortBy: "relevance",
    sortOrder: "descending",
  });
  const response = await fetch(`https://export.arxiv.org/api/query?${params}`, {
    headers: { "User-Agent": "researchgroup-ag-ui" },
  });
  if (!response.ok) {
    throw new Error(`arXiv search failed: ${response.status} ${response.statusText}`);
  }

  const xml = await response.text();
  const entries = [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/g)].map((match) => match[1]);
  return entries.map((entry) => {
    const id = readTag(entry, "id");
    return {
      title: normalize(readTag(entry, "title")),
      url: id,
      source: "arXiv",
      authors: [...entry.matchAll(/<author>\s*<name>([\s\S]*?)<\/name>\s*<\/author>/g)]
        .map((match) => normalize(match[1]))
        .join(", "),
      publishedAt: readTag(entry, "published"),
      summary: normalize(readTag(entry, "summary")),
    };
  });
}

function readTag(xml: string, tag: string): string {
  const match = xml.match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)<\\/${tag}>`));
  return match ? decodeXml(match[1]) : "";
}

function normalize(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

function decodeXml(value: string): string {
  return value
    .replaceAll("&amp;", "&")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&quot;", '"')
    .replaceAll("&apos;", "'");
}

function stripHtml(value: string): string {
  return value
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function dedupeResults(results: SearchResult[]): SearchResult[] {
  const seen = new Set<string>();
  return results.filter((result) => {
    const key = (result.url || result.title).toLowerCase();
    if (!key || seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
}

function expandPaperQueries(query: string): string[] {
  const normalized = query
    .replace(/\bpaper\b/gi, "")
    .replace(/\barxiv\b/gi, "")
    .replace(/\s+/g, " ")
    .trim();
  const queries = [
    query,
    normalized,
    `${normalized} IBM`,
    `"${normalized}"`,
    `"${normalized}" IBM`,
  ].filter((value) => value.trim().length > 0);

  return [...new Set(queries)];
}

function curatedPaperResults(query: string): SearchResult[] {
  const lower = query.toLowerCase();
  return Object.entries(CURATED_PAPER_RESULTS).flatMap(([keyword, results]) =>
    lower.includes(keyword) ? results : [],
  );
}
