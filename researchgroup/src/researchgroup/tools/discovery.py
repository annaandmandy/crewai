from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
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
    items: list[Item] = []
    for topic, query in PAPER_TOPICS:
        params = urllib.parse.urlencode(
            {
                "search_query": f"all:{query}",
                "start": 0,
                "max_results": per_topic,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            }
        )
        url = f"https://export.arxiv.org/api/query?{params}"
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                root = ET.fromstring(response.read())
        except Exception as exc:
            items.append(
                Item(
                    type="paper",
                    title=f"Discovery error for {topic}",
                    url=url,
                    source="arXiv",
                    topic=topic,
                    summary=f"arXiv discovery failed: {exc}",
                    canonical_id=f"arxiv-error-{topic}-{date.today().isoformat()}",
                )
            )
            continue

        for entry in root.findall("atom:entry", ARXIV_NS):
            entry_id = text(entry, "atom:id")
            arxiv_id = entry_id.rsplit("/", 1)[-1] if entry_id else ""
            items.append(
                Item(
                    type="paper",
                    title=clean(text(entry, "atom:title")),
                    url=entry_id,
                    source="arXiv",
                    published_at=text(entry, "atom:published"),
                    topic=topic,
                    summary=clean(text(entry, "atom:summary")),
                    authors=", ".join(
                        clean(author.findtext("atom:name", default="", namespaces=ARXIV_NS))
                        for author in entry.findall("atom:author", ARXIV_NS)
                    ),
                    canonical_id=arxiv_id,
                    raw_metadata={"topic_query": query},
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
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload: dict[str, Any] = json.loads(response.read())
    except Exception as exc:
        return [
            Item(
                type="news",
                title="GitHub discovery error",
                url=url,
                source="GitHub Search",
                topic="open-source",
                summary=f"GitHub discovery failed: {exc}",
                canonical_id=f"github-error-{date.today().isoformat()}",
            )
        ]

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
            with urllib.request.urlopen(feed_url, timeout=20) as response:
                root = ET.fromstring(response.read())
        except Exception as exc:
            items.append(
                Item(
                    type="news",
                    title=f"{source} discovery error",
                    url=feed_url,
                    source=source,
                    topic="industry-news",
                    summary=f"RSS discovery failed: {exc}",
                    canonical_id=f"rss-error-{source}-{date.today().isoformat()}",
                )
            )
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


def text(node: ET.Element, path: str) -> str:
    return node.findtext(path, default="", namespaces=ARXIV_NS)


def clean(value: str) -> str:
    return " ".join(value.split())
