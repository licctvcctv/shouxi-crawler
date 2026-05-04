from __future__ import annotations

import re
from urllib.parse import urljoin

from .grades import bucket_from_grade, clean_text, grade_text_from_parts
from .models import AjaxPage, CoinItem, ExportJob


AJAX_URL = "http://m.shouxi.com/data/ajax_item_list"
REFERER = "http://m.shouxi.com/data/item_list?keyword=&cid=1&crid=0&caid=0&orderb=0"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
SERVICE_BY_CRID = {"1": "PCGS", "18": "NGC"}
SERVICE_RE = re.compile(r"\b(PCGS|NGC)\b", re.I)


def build_form_data(job: ExportJob, page: int) -> dict[str, str]:
    return {
        "keyword": "",
        "cid": str(job.cid),
        "crid": str(job.crid),
        "caid": "0",
        "orderb": "0",
        "page": str(page),
    }


def build_headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Referer": REFERER,
        "X-Requested-With": "XMLHttpRequest",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    }


def service_from_item(raw: dict, job: ExportJob) -> str:
    crid_service = SERVICE_BY_CRID.get(clean_text(raw.get("grading_crid")))
    if crid_service:
        return crid_service
    for key in ("rate_str", "name", "desc"):
        match = SERVICE_RE.search(clean_text(raw.get(key)))
        if match:
            return match.group(1).upper()
    return job.service_name


def category_from_item(raw: dict, job: ExportJob) -> str:
    category_path = clean_text(raw.get("category"))
    if category_path:
        return category_path.split(">")[0].strip() or job.category_name
    return job.category_name


def image_urls_from_item(raw: dict) -> tuple[str, ...]:
    urls: list[str] = []
    seen: set[str] = set()
    for index in range(1, 9):
        url = clean_text(raw.get(f"item{index}_img_url"))
        if url and url not in seen:
            urls.append(url)
            seen.add(url)
    return tuple(urls)


def parse_ajax_response(payload: dict, job: ExportJob, *, include_vf_details: bool = False) -> AjaxPage:
    data = payload.get("data") or {}
    raw_items = data.get("item_list") or []
    items: list[CoinItem] = []
    for raw in raw_items:
        text = " ".join(clean_text(raw.get(key)) for key in ("no_grading_level", "rate_str", "name", "desc"))
        grade_text = grade_text_from_parts(raw.get("grading_level"), raw.get("grading_score"), text, include_vf_details=include_vf_details)
        bucket = bucket_from_grade(raw.get("grading_level"), raw.get("grading_score"), text, include_vf_details=include_vf_details)
        href = clean_text(raw.get("item_show_url")) or urljoin("http://m.shouxi.com", clean_text(raw.get("href")))
        items.append(
            CoinItem(
                iid=clean_text(raw.get("iid")),
                title=clean_text(raw.get("name")),
                category_name=category_from_item(raw, job),
                service=service_from_item(raw, job),
                grade_text=grade_text,
                bucket=bucket,
                rating_no=clean_text(raw.get("rating_no")),
                auction_name=clean_text(raw.get("as_name")),
                item_url=href,
                image_urls=image_urls_from_item(raw),
            )
        )

    return AjaxPage(
        page=int(data.get("page") or 0),
        limit=int(data.get("limit") or 0),
        total=int(data.get("total") or 0),
        items=tuple(items),
    )
