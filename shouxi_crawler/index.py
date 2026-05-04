from __future__ import annotations

import csv
from pathlib import Path

from .models import TaskResult


class CsvIndex:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.fieldnames = [
            "iid",
            "title",
            "category",
            "service",
            "grade",
            "bucket",
            "rating_no",
            "auction_name",
            "item_url",
            "side",
            "mode",
            "source_url",
            "output_path",
            "status",
            "error",
        ]

    def __enter__(self) -> "CsvIndex":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a", newline="", encoding="utf-8-sig")
        self.writer = csv.DictWriter(self.handle, fieldnames=self.fieldnames)
        if self.path.stat().st_size == 0:
            self.writer.writeheader()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.handle.close()

    def write(self, result: TaskResult) -> None:
        item = result.item
        self.writer.writerow(
            {
                "iid": item.iid,
                "title": item.title,
                "category": item.category_name,
                "service": item.service,
                "grade": item.grade_text or "",
                "bucket": item.bucket or "",
                "rating_no": item.rating_no,
                "auction_name": item.auction_name,
                "item_url": item.item_url,
                "side": result.side,
                "mode": result.mode,
                "source_url": result.source_url,
                "output_path": str(result.output_path),
                "status": result.status,
                "error": result.error,
            }
        )
        self.handle.flush()
