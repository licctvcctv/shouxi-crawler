from __future__ import annotations

from .models import ExportJob


CATEGORY_SLUGS = {
    "机制银币": "ji_zhi_yin_bi",
    "机制金币": "ji_zhi_jin_bi",
    "机制铜币": "ji_zhi_tong_bi",
}
CATEGORY_ALIASES = {
    "silver": "机制银币",
    "yin": "机制银币",
    "机制银币": "机制银币",
    "gold": "机制金币",
    "jin": "机制金币",
    "机制金币": "机制金币",
    "copper": "机制铜币",
    "tong": "机制铜币",
    "机制铜币": "机制铜币",
}


def build_default_jobs() -> tuple[ExportJob, ...]:
    return (
        ExportJob("机制银币", 1, "PCGS", 1),
        ExportJob("机制银币", 1, "NGC", 18),
        ExportJob("机制金币", 2, "PCGS", 1),
        ExportJob("机制金币", 2, "NGC", 18),
        ExportJob("机制铜币", 3, "PCGS", 1),
        ExportJob("机制铜币", 3, "NGC", 18),
    )


def filter_jobs(jobs: tuple[ExportJob, ...], categories: set[str], services: set[str]) -> tuple[ExportJob, ...]:
    return tuple(
        job
        for job in jobs
        if (not categories or job.category_name in categories)
        and (not services or job.service_name.upper() in services)
    )
