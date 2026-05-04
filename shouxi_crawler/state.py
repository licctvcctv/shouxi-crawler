from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class CrawlState:
    job_index: int = 0
    next_page: int = 1
    processed_items: int = 0
    saved_images: int = 0
    skipped_items: int = 0
    error_images: int = 0


def load_state(path: str | Path) -> CrawlState | None:
    state_path = Path(path)
    if not state_path.exists():
        return None
    data = json.loads(state_path.read_text(encoding="utf-8"))
    return CrawlState(
        job_index=int(data.get("job_index", 0)),
        next_page=int(data.get("next_page", 1)),
        processed_items=int(data.get("processed_items", 0)),
        saved_images=int(data.get("saved_images", 0)),
        skipped_items=int(data.get("skipped_items", 0)),
        error_images=int(data.get("error_images", 0)),
    )


def save_state(path: str | Path, state: CrawlState) -> None:
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(asdict(state), ensure_ascii=False, indent=2), encoding="utf-8")


def clear_state(path: str | Path) -> None:
    state_path = Path(path)
    if state_path.exists():
        state_path.unlink()
