from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "researchgroup.sqlite"


@dataclass(frozen=True)
class Item:
    type: str
    title: str
    url: str
    source: str
    published_at: str = ""
    topic: str = ""
    summary: str = ""
    authors: str = ""
    canonical_id: str = ""
    raw_metadata: dict[str, Any] | None = None

    @property
    def item_id(self) -> str:
        key = self.canonical_id or self.url or normalize_title(self.title)
        return hashlib.sha256(f"{self.type}:{key}".encode("utf-8")).hexdigest()[:24]


def normalize_title(title: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    return re.sub(r"\s+", " ", normalized)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DigestDB:
    def __init__(self, path: Path | str = DEFAULT_DB_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self.conn.close()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS items (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                url TEXT NOT NULL,
                canonical_id TEXT,
                source TEXT NOT NULL,
                published_at TEXT,
                topic TEXT,
                summary TEXT,
                authors TEXT,
                raw_metadata TEXT,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                selected_count INTEGER NOT NULL DEFAULT 0,
                UNIQUE(type, url),
                UNIQUE(type, canonical_id),
                UNIQUE(type, normalized_title)
            );

            CREATE TABLE IF NOT EXISTS daily_runs (
                run_date TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                research_report_path TEXT,
                news_report_path TEXT
            );

            CREATE TABLE IF NOT EXISTS daily_selections (
                run_date TEXT NOT NULL,
                item_id TEXT NOT NULL,
                rank INTEGER NOT NULL,
                report_type TEXT NOT NULL,
                selected_at TEXT NOT NULL,
                PRIMARY KEY (run_date, item_id, report_type),
                FOREIGN KEY(item_id) REFERENCES items(id)
            );
            """
        )
        self.conn.commit()

    def upsert_candidates(self, items: Iterable[Item]) -> None:
        now = utc_now()
        for item in items:
            if not item.title or not item.url:
                continue
            cursor = self.conn.execute(
                """
                INSERT OR IGNORE INTO items (
                    id, type, title, normalized_title, url, canonical_id, source,
                    published_at, topic, summary, authors, raw_metadata,
                    first_seen_at, last_seen_at, selected_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    item.item_id,
                    item.type,
                    item.title.strip(),
                    normalize_title(item.title),
                    item.url.strip(),
                    item.canonical_id.strip() if item.canonical_id else None,
                    item.source,
                    item.published_at,
                    item.topic,
                    item.summary.strip(),
                    item.authors,
                    json.dumps(item.raw_metadata or {}, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            if cursor.rowcount == 0:
                self.conn.execute(
                    """
                    UPDATE items
                    SET last_seen_at = ?,
                        raw_metadata = ?
                    WHERE type = ?
                      AND (
                        url = ?
                        OR normalized_title = ?
                        OR (canonical_id IS NOT NULL AND canonical_id = ?)
                      )
                    """,
                    (
                        now,
                        json.dumps(item.raw_metadata or {}, ensure_ascii=False),
                        item.type,
                        item.url.strip(),
                        normalize_title(item.title),
                        item.canonical_id.strip() if item.canonical_id else None,
                    ),
                )
        self.conn.commit()

    def select_unseen(self, item_type: str, limit: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT *
            FROM items
            WHERE type = ?
              AND id NOT IN (SELECT item_id FROM daily_selections)
            ORDER BY
              CASE WHEN published_at IS NULL OR published_at = '' THEN 1 ELSE 0 END,
              published_at DESC,
              first_seen_at DESC
            LIMIT ?
            """,
            (item_type, limit),
        ).fetchall()

    def record_run(
        self,
        run_date: str,
        research_items: list[sqlite3.Row],
        news_items: list[sqlite3.Row],
        research_report_path: Path,
        news_report_path: Path,
    ) -> None:
        now = utc_now()
        self.conn.execute(
            """
            INSERT INTO daily_runs (
                run_date, created_at, research_report_path, news_report_path
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(run_date) DO UPDATE SET
                research_report_path = excluded.research_report_path,
                news_report_path = excluded.news_report_path
            """,
            (run_date, now, str(research_report_path), str(news_report_path)),
        )
        self._record_selection(run_date, "research", research_items)
        self._record_selection(run_date, "news", news_items)
        self.conn.commit()

    def _record_selection(
        self, run_date: str, report_type: str, items: list[sqlite3.Row]
    ) -> None:
        now = utc_now()
        for rank, item in enumerate(items, start=1):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO daily_selections (
                    run_date, item_id, rank, report_type, selected_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (run_date, item["id"], rank, report_type, now),
            )
            self.conn.execute(
                "UPDATE items SET selected_count = selected_count + 1 WHERE id = ?",
                (item["id"],),
            )


def rows_to_markdown(rows: list[sqlite3.Row]) -> str:
    chunks: list[str] = []
    for index, row in enumerate(rows, start=1):
        chunks.append(
            "\n".join(
                [
                    f"{index}. {row['title']}",
                    f"   - Type: {row['type']}",
                    f"   - Topic: {row['topic'] or 'uncategorized'}",
                    f"   - Source: {row['source']}",
                    f"   - Published: {row['published_at'] or 'unknown'}",
                    f"   - URL: {row['url']}",
                    f"   - Authors: {row['authors'] or 'unknown'}",
                    f"   - Summary: {row['summary'] or 'No summary available.'}",
                ]
            )
        )
    return "\n\n".join(chunks)
