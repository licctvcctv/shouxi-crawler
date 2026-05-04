from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ExportJob:
    category_name: str
    cid: int
    service_name: str
    crid: int


@dataclass(frozen=True)
class CoinItem:
    iid: str
    title: str
    category_name: str
    service: str
    grade_text: str | None
    bucket: str | None
    rating_no: str
    auction_name: str
    item_url: str
    image_urls: tuple[str, ...]


@dataclass(frozen=True)
class AjaxPage:
    page: int
    limit: int
    total: int
    items: tuple[CoinItem, ...]


@dataclass(frozen=True)
class ImageTask:
    item: CoinItem
    side: str
    mode: str
    source_url: str
    output_path: Path


@dataclass(frozen=True)
class TaskResult:
    item: CoinItem
    side: str
    mode: str
    source_url: str
    output_path: Path
    status: str
    error: str = ""


@dataclass(frozen=True)
class ProxyCredential:
    ip: str
    port: str
    user: str = ""
    pwd: str = ""
    deadline: str = ""


@dataclass(frozen=True)
class CrawlConfig:
    output: Path = Path("data/images")
    state_file: Path = Path("data/crawl_state.json")
    resume: bool = True
    start_page: int = 1
    max_pages: int = 0
    limit_items: int = 0
    delay: float = 1.0
    timeout: float = 30.0
    page_workers: int = 2
    image_workers: int = 4
    overwrite: bool = False
    dry_run: bool = False
    include_vf_details: bool = False
    categories: tuple[str, ...] = field(default_factory=tuple)
    services: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ProxyConfig:
    enabled: bool = False
    endpoint: str = "https://api.douyadaili.com/proxy/"
    service: str = "GetUnl"
    authkey: str = ""
    num: int = 5
    lifetime: int = 0
    prot: int = 0
    format: str = "txt"
    cstmfmt: str = "{ip}|{port}|{user}|{pwd}|{deadline}"
    separator: str = "\\r\\n"
    detail: int = 1
    distinct: int = 0
    portlen: int = 0
    scheme: str = "http"
    refresh_threshold: int = 2
    request_timeout: float = 15.0
    max_retries: int = 3


@dataclass(frozen=True)
class AppConfig:
    crawl: CrawlConfig = field(default_factory=CrawlConfig)
    proxy: ProxyConfig = field(default_factory=ProxyConfig)
