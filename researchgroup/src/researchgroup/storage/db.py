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
        self._migrate_schema()
        self.conn.commit()

    def _migrate_schema(self) -> None:
        self._migrate_daily_runs_table()

        daily_runs_columns = self._columns("daily_runs")
        if "run_id" not in daily_runs_columns:
            self.conn.execute("ALTER TABLE daily_runs ADD COLUMN run_id TEXT")
        if "run_number" not in daily_runs_columns:
            self.conn.execute("ALTER TABLE daily_runs ADD COLUMN run_number INTEGER")

        daily_selections_columns = self._columns("daily_selections")
        if "run_id" not in daily_selections_columns:
            self.conn.execute("ALTER TABLE daily_selections ADD COLUMN run_id TEXT")

        self.conn.execute(
            """
            UPDATE daily_runs
            SET run_number = COALESCE(run_number, 1),
                run_id = COALESCE(run_id, run_date || '-1')
            WHERE run_id IS NULL OR run_number IS NULL
            """
        )
        self.conn.execute(
            """
            UPDATE daily_selections
            SET run_id = COALESCE(run_id, run_date || '-1')
            WHERE run_id IS NULL
            """
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_daily_runs_run_date ON daily_runs(run_date)"
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_daily_selections_run_id
            ON daily_selections(run_id)
            """
        )

    def _migrate_daily_runs_table(self) -> None:
        table_info = self.conn.execute("PRAGMA table_info(daily_runs)").fetchall()
        run_date_pk = any(row["name"] == "run_date" and row["pk"] for row in table_info)
        if not run_date_pk:
            return

        columns = {row["name"] for row in table_info}
        run_id_expr = (
            "COALESCE(run_id, run_date || '-1')"
            if "run_id" in columns
            else "run_date || '-1'"
        )
        run_number_expr = (
            "COALESCE(run_number, 1)" if "run_number" in columns else "1"
        )

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_runs_new (
                run_id TEXT PRIMARY KEY,
                run_date TEXT NOT NULL,
                run_number INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                research_report_path TEXT,
                news_report_path TEXT
            );
            """
        )
        self.conn.execute(
            f"""
            INSERT OR IGNORE INTO daily_runs_new (
                run_id, run_date, run_number, created_at,
                research_report_path, news_report_path
            )
            SELECT
                {run_id_expr} AS run_id,
                run_date,
                {run_number_expr} AS run_number,
                created_at,
                research_report_path,
                news_report_path
            FROM daily_runs;
            """
        )
        self.conn.execute("DROP TABLE daily_runs")
        self.conn.execute("ALTER TABLE daily_runs_new RENAME TO daily_runs")

    def _legacy_migrate_schema(self) -> None:
        daily_runs_columns = self._columns("daily_runs")
        if "run_id" not in daily_runs_columns:
            self.conn.execute("ALTER TABLE daily_runs ADD COLUMN run_id TEXT")
        if "run_number" not in daily_runs_columns:
            self.conn.execute("ALTER TABLE daily_runs ADD COLUMN run_number INTEGER")

        daily_selections_columns = self._columns("daily_selections")
        if "run_id" not in daily_selections_columns:
            self.conn.execute("ALTER TABLE daily_selections ADD COLUMN run_id TEXT")

        self.conn.execute(
            """
            UPDATE daily_runs
            SET run_number = COALESCE(run_number, 1),
                run_id = COALESCE(run_id, run_date || '-1')
            WHERE run_id IS NULL OR run_number IS NULL
            """
        )
        self.conn.execute(
            """
            UPDATE daily_selections
            SET run_id = COALESCE(run_id, run_date || '-1')
            WHERE run_id IS NULL
            """
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_daily_runs_run_id ON daily_runs(run_id)"
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_daily_selections_run_id
            ON daily_selections(run_id)
            """
        )

    def _columns(self, table: str) -> set[str]:
        return {
            row["name"]
            for row in self.conn.execute(f"PRAGMA table_info({table})").fetchall()
        }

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

    def delete_error_placeholders(self) -> int:
        rows = self.conn.execute(
            """
            SELECT id
            FROM items
            WHERE lower(title) LIKE '%discovery error%'
               OR lower(summary) LIKE '%discovery failed%'
               OR lower(canonical_id) LIKE '%-error-%'
            """
        ).fetchall()
        ids = [row["id"] for row in rows]
        if not ids:
            return 0

        placeholders = ",".join("?" for _ in ids)
        self.conn.execute(
            f"DELETE FROM daily_selections WHERE item_id IN ({placeholders})",
            ids,
        )
        self.conn.execute(
            f"DELETE FROM items WHERE id IN ({placeholders})",
            ids,
        )
        self.conn.commit()
        return len(ids)

    def next_run(self, run_date: str) -> tuple[str, int]:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(run_number), 0) AS max_run FROM daily_runs WHERE run_date = ?",
            (run_date,),
        ).fetchone()
        run_number = int(row["max_run"] or 0) + 1
        return f"{run_date}-{run_number}", run_number

    def clear_run_selections(self, run_id: str) -> None:
        self.conn.execute(
            "DELETE FROM daily_selections WHERE run_id = ?",
            (run_id,),
        )
        self.conn.commit()

    def select_unseen(self, item_type: str, limit: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT *
            FROM items
            WHERE type = ?
              AND id NOT IN (SELECT item_id FROM daily_selections)
              AND lower(title) NOT LIKE '%discovery error%'
              AND lower(summary) NOT LIKE '%discovery failed%'
              AND lower(coalesce(canonical_id, '')) NOT LIKE '%-error-%'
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
        run_id: str,
        run_number: int,
        research_items: list[sqlite3.Row],
        news_items: list[sqlite3.Row],
        research_report_path: Path,
        news_report_path: Path,
    ) -> None:
        now = utc_now()
        self.conn.execute(
            """
            INSERT INTO daily_runs (
                run_date, created_at, research_report_path, news_report_path,
                run_id, run_number
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                research_report_path = excluded.research_report_path,
                news_report_path = excluded.news_report_path,
                created_at = excluded.created_at
            """,
            (
                run_date,
                now,
                str(research_report_path),
                str(news_report_path),
                run_id,
                run_number,
            ),
        )
        self._record_selection(run_date, run_id, "research", research_items)
        self._record_selection(run_date, run_id, "news", news_items)
        self.conn.commit()

    def _record_selection(
        self, run_date: str, run_id: str, report_type: str, items: list[sqlite3.Row]
    ) -> None:
        now = utc_now()
        for rank, item in enumerate(items, start=1):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO daily_selections (
                    run_date, item_id, rank, report_type, selected_at, run_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_date, item["id"], rank, report_type, now, run_id),
            )
            self.conn.execute(
                "UPDATE items SET selected_count = selected_count + 1 WHERE id = ?",
                (item["id"],),
            )

    def selection_history(self, limit: int = 200) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT
                s.run_date,
                s.run_id,
                s.rank,
                s.report_type,
                s.selected_at,
                i.type,
                i.title,
                i.url,
                i.source,
                i.published_at,
                i.topic,
                i.authors,
                i.selected_count
            FROM daily_selections s
            JOIN items i ON i.id = s.item_id
            ORDER BY s.selected_at DESC, s.run_id DESC, s.report_type, s.rank
            LIMIT ?
            """,
            (limit,),
        ).fetchall()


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
