from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from researchgroup.crew import Researchgroup
from researchgroup.storage.db import (
    DEFAULT_DB_PATH,
    DigestDB,
    rows_to_markdown,
)
from researchgroup.tools.discovery import discover_news, discover_papers


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def run_daily_digest() -> None:
    run_date = date.today().isoformat()

    db = DigestDB()
    try:
        run_id, run_number = db.next_run(run_date)
        report_dir = PROJECT_ROOT / "reports" / run_date / str(run_number)
        report_dir.mkdir(parents=True, exist_ok=True)
        print(f"Starting run {run_id}.")

        print("Discovering papers...")
        candidates = discover_papers(per_topic=4)
        print(f"Discovered {len(candidates)} paper candidates.")

        print("Discovering news and tools...")
        candidates.extend(discover_news(days=7, github_limit=16))
        print(f"Discovered {len(candidates)} total candidates.")

        db.upsert_candidates(candidates)
        removed_placeholders = db.delete_error_placeholders()
        if removed_placeholders:
            print(f"Removed {removed_placeholders} discovery error placeholders from DB.")

        db.clear_run_selections(run_id)
        research_items = db.select_unseen("paper", 10)
        news_items = db.select_unseen("news", 15)
        print(f"Selected {len(research_items)} papers and {len(news_items)} news/tool items.")

        research_report_path = report_dir / "research.md"
        news_report_path = report_dir / "news.md"
        db.record_run(
            run_date,
            run_id,
            run_number,
            research_items,
            news_items,
            research_report_path,
            news_report_path,
        )

        inputs = {
            "topic": "LLMs, AI agents, RAG, multimodal models, evaluation, inference, and AI tools",
            "current_year": str(date.today().year),
            "run_date": run_date,
            "run_id": run_id,
            "report_dir": str(report_dir.relative_to(PROJECT_ROOT)),
            "database_path": str(DEFAULT_DB_PATH.relative_to(PROJECT_ROOT)),
            "research_items": rows_to_markdown(research_items),
            "news_items": rows_to_markdown(news_items),
            "research_references": references_json(research_items),
            "news_references": references_json(news_items),
        }

        Researchgroup().crew().kickoff(inputs=inputs)
        Researchgroup().translation_crew().kickoff(
            inputs={
                "run_date": run_date,
                "run_id": run_id,
                "report_dir": str(report_dir.relative_to(PROJECT_ROOT)),
                "research_report_markdown": read_report(research_report_path),
                "news_report_markdown": read_report(news_report_path),
            }
        )
    finally:
        db.close()


def references_json(rows: list[Any]) -> str:
    payload = [
        {
            "title": row["title"],
            "url": row["url"],
            "source": row["source"],
            "published_at": row["published_at"],
            "topic": row["topic"],
            "authors": row["authors"],
        }
        for row in rows
    ]
    return json.dumps(payload, indent=2, ensure_ascii=False)


def read_report(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Expected report was not created: {path}")
    return path.read_text(encoding="utf-8")
