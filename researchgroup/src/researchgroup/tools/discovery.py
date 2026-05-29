from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from researchgroup.storage.db import Item


ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom"}

PAPER_TOPICS = [
    ("reasoning", '"large language model" reasoning'),
    ("agents", '"large language model" agents'),
    ("rag", '"retrieval augmented generation"'),
    ("multimodal", '"multimodal large language model"'),
    ("inference", '"large language model" inference optimization'),
    ("alignment", '"large language model" alignment safety'),
    ("evaluation", '"large language model" evaluation benchmark'),
    ("small-models", '"small language model"'),
    ("tool-use", '"large language model" tool use'),
    ("data", '"large language model" dataset'),
]

NEWS_FEEDS = [
    ("OpenAI Blog", "https://openai.com/news/rss.xml"),
    ("Anthropic News", "https://www.anthropic.com/news/rss.xml"),
    ("Google AI Blog", "https://blog.google/technology/ai/rss/"),
    ("Hugging Face Blog", "https://huggingface.co/blog/feed.xml"),
]


def discover_papers(per_topic: int = 4) -> list[Item]:
    query = " OR ".join(f"all:{topic_query}" for _, topic_query in PAPER_TOPICS)
    max_results = min(max(per_topic * len(PAPER_TOPICS), 20), 60)
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    url = f"https://export.arxiv.org/api/query?{params}"
    root = fetch_arxiv_feed(url, "combined-llm")
    if root is None:
        hf_items = discover_papers_huggingface_daily(limit=max_results)
        if hf_items:
            return hf_items
        return discover_papers_semantic_scholar(limit=max_results)

    items: list[Item] = []
    for entry in root.findall("atom:entry", ARXIV_NS):
        entry_id = text(entry, "atom:id")
        arxiv_id = entry_id.rsplit("/", 1)[-1] if entry_id else ""
        title = clean(text(entry, "atom:title"))
        summary = clean(text(entry, "atom:summary"))
        items.append(
            Item(
                type="paper",
                title=title,
                url=entry_id,
                source="arXiv",
                published_at=text(entry, "atom:published"),
                topic=classify_paper_topic(title, summary),
                summary=summary,
                authors=", ".join(
                    clean(author.findtext("atom:name", default="", namespaces=ARXIV_NS))
                    for author in entry.findall("atom:author", ARXIV_NS)
                ),
                canonical_id=arxiv_id,
                raw_metadata={
                    "topic_query": "combined",
                    "arxiv_query": query,
                },
            )
        )
    if not items:
        hf_items = discover_papers_huggingface_daily(limit=max_results)
        if hf_items:
            return hf_items
        return discover_papers_semantic_scholar(limit=max_results)
    return items


def discover_papers_huggingface_daily(limit: int = 40) -> list[Item]:
    url = "https://huggingface.co/api/daily_papers"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "researchgroup-daily-digest/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload: list[dict[str, Any]] = json.loads(response.read())
    except Exception as exc:
        print(f"Hugging Face Daily Papers discovery skipped: {exc}")
        return []

    items: list[Item] = []
    for record in payload[:limit]:
        paper = record.get("paper") or {}
        arxiv_id = paper.get("id") or ""
        title = clean(paper.get("title") or "")
        summary = clean(paper.get("summary") or paper.get("ai_summary") or "")
        if not arxiv_id or not title:
            continue
        items.append(
            Item(
                type="paper",
                title=title,
                url=f"https://huggingface.co/papers/{arxiv_id}",
                source="Hugging Face Daily Papers",
                published_at=paper.get("publishedAt") or paper.get("submittedOnDailyAt") or "",
                topic=classify_paper_topic(title, summary),
                summary=summary,
                authors=", ".join(
                    clean(author.get("name") or "")
                    for author in paper.get("authors", [])
                ),
                canonical_id=arxiv_id,
                raw_metadata=paper,
            )
        )
    return items


def discover_papers_semantic_scholar(limit: int = 40) -> list[Item]:
    params = urllib.parse.urlencode(
        {
            "query": "large language model OR LLM OR retrieval augmented generation OR AI agents",
            "limit": min(limit, 50),
            "fields": "title,url,abstract,year,authors,externalIds",
        }
    )
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?{params}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "researchgroup-daily-digest/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload: dict[str, Any] = json.loads(response.read())
    except Exception as exc:
        print(f"Semantic Scholar paper discovery skipped: {exc}")
        return []

    items: list[Item] = []
    for paper in payload.get("data", []):
        title = clean(paper.get("title") or "")
        summary = clean(paper.get("abstract") or "")
        arxiv_id = (paper.get("externalIds") or {}).get("ArXiv")
        doi = (paper.get("externalIds") or {}).get("DOI")
        url_value = paper.get("url") or (
            f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ""
        )
        if not title or not url_value:
            continue
        items.append(
            Item(
                type="paper",
                title=title,
                url=url_value,
                source="Semantic Scholar",
                published_at=str(paper.get("year") or ""),
                topic=classify_paper_topic(title, summary),
                summary=summary,
                authors=", ".join(
                    clean(author.get("name") or "")
                    for author in paper.get("authors", [])
                ),
                canonical_id=arxiv_id or doi or url_value,
                raw_metadata=paper,
            )
        )
    return items


def discover_news(days: int = 7, github_limit: int = 12) -> list[Item]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items = discover_github_tools(cutoff, github_limit)
    items.extend(discover_rss_news(cutoff))
    return items


def discover_github_tools(cutoff: datetime, limit: int) -> list[Item]:
    pushed = cutoff.date().isoformat()
    query = f'(llm OR "large language model" OR rag OR agents) pushed:>={pushed}'
    params = urllib.parse.urlencode(
        {"q": query, "sort": "stars", "order": "desc", "per_page": limit}
    )
    url = f"https://api.github.com/search/repositories?{params}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "researchgroup-daily-digest",
            **(
                {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
                if os.environ.get("GITHUB_TOKEN")
                else {}
            ),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload: dict[str, Any] = json.loads(response.read())
    except Exception as exc:
        print(f"GitHub discovery skipped: {exc}")
        return []

    items: list[Item] = []
    for repo in payload.get("items", []):
        full_name = repo.get("full_name", "")
        items.append(
            Item(
                type="news",
                title=f"{full_name}: {repo.get('description') or 'No description'}",
                url=repo.get("html_url", ""),
                source="GitHub Search",
                published_at=repo.get("pushed_at", ""),
                topic="open-source",
                summary=(
                    f"Stars: {repo.get('stargazers_count', 0)}. "
                    f"Language: {repo.get('language') or 'unknown'}. "
                    f"Recently pushed repository related to LLMs, RAG, or agents."
                ),
                authors=repo.get("owner", {}).get("login", ""),
                canonical_id=f"github:{full_name}",
                raw_metadata=repo,
            )
        )
    return items


def discover_rss_news(cutoff: datetime) -> list[Item]:
    items: list[Item] = []
    for source, feed_url in NEWS_FEEDS:
        try:
            request = urllib.request.Request(
                feed_url,
                headers={
                    "Accept": "application/rss+xml, application/xml, text/xml, */*",
                    "User-Agent": "Mozilla/5.0 researchgroup-daily-digest/0.1",
                },
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                root = ET.fromstring(response.read())
        except Exception as exc:
            print(f"{source} discovery skipped: {exc}")
            continue

        for node in root.findall(".//item"):
            published = parse_feed_date(node.findtext("pubDate", default=""))
            if published and published < cutoff:
                continue
            link = node.findtext("link", default="")
            title = clean(node.findtext("title", default=""))
            if not title or not link:
                continue
            items.append(
                Item(
                    type="news",
                    title=title,
                    url=link,
                    source=source,
                    published_at=published.isoformat() if published else "",
                    topic="industry-news",
                    summary=clean(node.findtext("description", default="")),
                    canonical_id=link,
                )
            )
    return items


def parse_feed_date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return None


def fetch_arxiv_feed(url: str, topic: str) -> ET.Element | None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "researchgroup-daily-digest/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return ET.fromstring(response.read())
    except urllib.error.HTTPError as exc:
        print(f"arXiv discovery skipped for {topic}: HTTP {exc.code}")
        return None
    except Exception as exc:
        print(f"arXiv discovery skipped for {topic}: {exc}")
        return None


def text(node: ET.Element, path: str) -> str:
    return node.findtext(path, default="", namespaces=ARXIV_NS)


def clean(value: str) -> str:
    return " ".join(value.split())


def classify_paper_topic(title: str, summary: str) -> str:
    text_value = f"{title} {summary}".lower()
    topic_keywords = [
        ("rag", ["retrieval", "rag", "retrieval-augmented"]),
        ("agents", ["agent", "multi-agent", "tool-using"]),
        ("reasoning", ["reasoning", "chain-of-thought", "planning"]),
        ("multimodal", ["multimodal", "vision-language", "image", "video"]),
        ("inference", ["inference", "serving", "quantization", "latency"]),
        ("alignment", ["alignment", "safety", "preference", "rlhf"]),
        ("evaluation", ["evaluation", "benchmark", "eval"]),
        ("small-models", ["small language model", "slm", "efficient model"]),
        ("tool-use", ["tool use", "function calling", "api call"]),
        ("data", ["dataset", "data curation", "synthetic data"]),
    ]
    for topic, keywords in topic_keywords:
        if any(keyword in text_value for keyword in keywords):
            return topic
    return "llm-general"
