from __future__ import annotations

import tomllib
from pathlib import Path

from .jobs import CATEGORY_ALIASES
from .models import AppConfig, CrawlConfig, ProxyConfig


def parse_categories(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        for part in str(value).split(","):
            key = part.strip()
            if not key:
                continue
            if key not in CATEGORY_ALIASES:
                raise ValueError(f"未知分类: {key}")
            mapped = CATEGORY_ALIASES[key]
            if mapped not in result:
                result.append(mapped)
    return tuple(result)


def parse_services(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        for part in str(value).split(","):
            key = part.strip().upper()
            if not key:
                continue
            if key not in {"PCGS", "NGC"}:
                raise ValueError(f"未知评级公司: {key}")
            if key not in result:
                result.append(key)
    return tuple(result)


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    raw = tomllib.loads(config_path.read_text(encoding="utf-8"))
    crawl_raw = raw.get("crawl", {})
    proxy_raw = raw.get("proxy", {})
    base_dir = config_path.resolve().parent

    def resolve_project_path(value: str, default: str) -> Path:
        raw_path = Path(value or default)
        return raw_path if raw_path.is_absolute() else base_dir / raw_path

    crawl = CrawlConfig(
        output=resolve_project_path(crawl_raw.get("output", "data/images"), "data/images"),
        state_file=resolve_project_path(crawl_raw.get("state_file", "data/crawl_state.json"), "data/crawl_state.json"),
        resume=bool(crawl_raw.get("resume", True)),
        start_page=int(crawl_raw.get("start_page", 1)),
        max_pages=int(crawl_raw.get("max_pages", 0)),
        limit_items=int(crawl_raw.get("limit_items", 0)),
        delay=float(crawl_raw.get("delay", 1.0)),
        timeout=float(crawl_raw.get("timeout", 30.0)),
        page_workers=int(crawl_raw.get("page_workers", 2)),
        image_workers=int(crawl_raw.get("image_workers", 4)),
        overwrite=bool(crawl_raw.get("overwrite", False)),
        dry_run=bool(crawl_raw.get("dry_run", False)),
        include_vf_details=bool(crawl_raw.get("include_vf_details", False)),
        categories=parse_categories(tuple(crawl_raw.get("categories", []))),
        services=parse_services(tuple(crawl_raw.get("services", []))),
    )
    proxy = ProxyConfig(
        enabled=bool(proxy_raw.get("enabled", False)),
        endpoint=str(proxy_raw.get("endpoint", "https://api.douyadaili.com/proxy/")),
        service=str(proxy_raw.get("service", "GetUnl")),
        authkey=str(proxy_raw.get("authkey", "")),
        num=int(proxy_raw.get("num", 5)),
        lifetime=int(proxy_raw.get("lifetime", 0)),
        prot=int(proxy_raw.get("prot", 0)),
        format=str(proxy_raw.get("format", "txt")),
        cstmfmt=str(proxy_raw.get("cstmfmt", "{ip}|{port}|{user}|{pwd}|{deadline}")),
        separator=str(proxy_raw.get("separator", "\\r\\n")),
        detail=int(proxy_raw.get("detail", 1)),
        distinct=int(proxy_raw.get("distinct", 0)),
        portlen=int(proxy_raw.get("portlen", 0)),
        scheme=str(proxy_raw.get("scheme", "http")),
        refresh_threshold=int(proxy_raw.get("refresh_threshold", 2)),
        request_timeout=float(proxy_raw.get("request_timeout", 15.0)),
        max_retries=int(proxy_raw.get("max_retries", 3)),
    )
    return AppConfig(crawl=crawl, proxy=proxy)


def merge_cli_overrides(config: AppConfig, args) -> AppConfig:
    crawl = config.crawl
    categories = parse_categories(args.category) if args.category else crawl.categories
    services = parse_services(args.service) if args.service else crawl.services
    output = Path(args.output) if args.output else crawl.output
    merged_crawl = CrawlConfig(
        output=output,
        state_file=crawl.state_file,
        resume=crawl.resume,
        start_page=args.start_page if args.start_page is not None else crawl.start_page,
        max_pages=args.max_pages if args.max_pages is not None else crawl.max_pages,
        limit_items=args.limit_items if args.limit_items is not None else crawl.limit_items,
        delay=args.delay if args.delay is not None else crawl.delay,
        timeout=args.timeout if args.timeout is not None else crawl.timeout,
        page_workers=args.page_workers if args.page_workers is not None else crawl.page_workers,
        image_workers=args.workers if args.workers is not None else crawl.image_workers,
        overwrite=bool(args.overwrite) or crawl.overwrite,
        dry_run=bool(args.dry_run) or crawl.dry_run,
        include_vf_details=bool(args.include_vf_details) or crawl.include_vf_details,
        categories=categories,
        services=services,
    )
    proxy = config.proxy
    if args.no_proxy:
        proxy = ProxyConfig(enabled=False)
    elif args.proxy_enabled:
        proxy = ProxyConfig(**{**proxy.__dict__, "enabled": True})
    return AppConfig(crawl=merged_crawl, proxy=proxy)
