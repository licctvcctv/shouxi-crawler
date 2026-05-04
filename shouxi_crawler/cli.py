from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from .config import load_config, merge_cli_overrides
from .http_client import HttpClient
from .jobs import build_default_jobs
from .models import AppConfig
from .runner import crawl


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="首席收藏 PCGS/NGC 机制币抓取器")
    parser.add_argument("--config", default="config.toml", help="配置文件路径，默认 config.toml")
    parser.add_argument("--output", default=None, help="覆盖配置里的输出目录")
    parser.add_argument("--start-page", type=int, default=None)
    parser.add_argument("--max-pages", type=int, default=None)
    parser.add_argument("--limit-items", type=int, default=None)
    parser.add_argument("--delay", type=float, default=None)
    parser.add_argument("--timeout", type=float, default=None)
    parser.add_argument("--page-workers", type=int, default=None)
    parser.add_argument("--workers", type=int, default=None, help="图片下载/切图线程数")
    parser.add_argument("--category", action="append", default=[])
    parser.add_argument("--service", action="append", default=[])
    parser.add_argument("--include-vf-details", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--proxy-enabled", action="store_true", help="临时启用配置里的代理池")
    parser.add_argument("--no-proxy", action="store_true", help="临时关闭代理池")
    parser.add_argument("--dump-jobs", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def load_app_config(config_path: str) -> AppConfig:
    path = Path(config_path)
    if path.exists():
        return load_config(path)
    fallback = Path(__file__).resolve().parents[1] / "config.example.toml"
    return load_config(fallback)


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.dump_jobs:
        print(json.dumps([job.__dict__ for job in build_default_jobs()], ensure_ascii=False, indent=2))
        return 0

    config = merge_cli_overrides(load_app_config(args.config), args)
    http_client = HttpClient(config.crawl.timeout, config.proxy)
    return crawl(config, http_client)


if __name__ == "__main__":
    raise SystemExit(main())
