from __future__ import annotations

import threading
from typing import Any

import requests

from .models import ProxyConfig
from .proxy_pool import ProxyPool
from .shouxi_api import REFERER, USER_AGENT


_thread_local = threading.local()


def thread_session() -> requests.Session:
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        _thread_local.session = session
    return session


class HttpClient:
    def __init__(self, timeout: float, proxy_config: ProxyConfig, proxy_pool: ProxyPool | None = None) -> None:
        self.timeout = timeout
        self.proxy_config = proxy_config
        self.proxy_pool = proxy_pool or ProxyPool(proxy_config)

    def _proxy(self) -> dict[str, str] | None:
        return self.proxy_pool.requests_proxy() if self.proxy_config.enabled else None

    def post_json(self, url: str, *, data: dict[str, str], headers: dict[str, str]) -> dict:
        last_error: Exception | None = None
        tries = max(1, self.proxy_config.max_retries if self.proxy_config.enabled else 1)
        for _ in range(tries):
            try:
                response = thread_session().post(url, data=data, headers=headers, timeout=self.timeout, proxies=self._proxy())
                response.raise_for_status()
                return response.json()
            except Exception as exc:
                last_error = exc
        raise last_error or RuntimeError("请求失败")

    def get_bytes(self, url: str) -> bytes:
        headers = {"User-Agent": USER_AGENT, "Referer": REFERER}
        last_error: Exception | None = None
        tries = max(1, self.proxy_config.max_retries if self.proxy_config.enabled else 1)
        for _ in range(tries):
            try:
                response = thread_session().get(url, headers=headers, timeout=self.timeout, proxies=self._proxy())
                response.raise_for_status()
                return response.content
            except Exception as exc:
                last_error = exc
        raise last_error or RuntimeError("请求失败")
