from __future__ import annotations

import json
import threading
from itertools import cycle
from typing import Any
from urllib.parse import quote

import requests

from .models import ProxyConfig, ProxyCredential


def proxy_to_requests_dict(proxy: ProxyCredential, scheme: str = "http") -> dict[str, str]:
    auth = ""
    if proxy.user or proxy.pwd:
        auth = f"{quote(proxy.user, safe='')}:{quote(proxy.pwd, safe='')}@"
    url = f"{scheme}://{auth}{proxy.ip}:{proxy.port}"
    return {"http": url, "https": url}


class ProxyProvider:
    def __init__(self, config: ProxyConfig, session: requests.Session | None = None) -> None:
        self.config = config
        self.session = session or requests.Session()

    def build_params(self) -> dict[str, Any]:
        return {
            "service": self.config.service,
            "authkey": self.config.authkey,
            "num": self.config.num,
            "lifetime": self.config.lifetime,
            "prot": self.config.prot,
            "format": self.config.format,
            "cstmfmt": self.config.cstmfmt,
            "separator": self.config.separator,
            "detail": self.config.detail,
            "distinct": self.config.distinct,
            "portlen": self.config.portlen,
        }

    @staticmethod
    def parse_payload(payload: Any) -> list[ProxyCredential]:
        if isinstance(payload, str):
            text = payload.strip()
            if not text:
                return []
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                proxies = []
                for line in text.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    if "|" in line:
                        parts = line.split("|")
                        if len(parts) >= 2:
                            proxies.append(
                                ProxyCredential(
                                    parts[0].strip(),
                                    parts[1].strip(),
                                    parts[2].strip() if len(parts) > 2 else "",
                                    parts[3].strip() if len(parts) > 3 else "",
                                    parts[4].strip() if len(parts) > 4 else "",
                                )
                            )
                        continue

                    endpoint = line.split()[0]
                    parts = endpoint.split(":")
                    if len(parts) >= 2:
                        proxies.append(
                            ProxyCredential(
                                ip=parts[0].strip(),
                                port=parts[1].strip(),
                                user="",
                                pwd="",
                                deadline="",
                            )
                        )
                return proxies

        if isinstance(payload, dict):
            data = payload.get("data") or payload.get("list") or payload.get("proxy") or payload
            if isinstance(data, dict):
                data = [data]
            if isinstance(data, list):
                proxies = []
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    ip = str(item.get("ip") or "").strip()
                    port = str(item.get("port") or "").strip()
                    if ip and port:
                        proxies.append(
                            ProxyCredential(
                                ip=ip,
                                port=port,
                                user=str(item.get("user") or ""),
                                pwd=str(item.get("pwd") or ""),
                                deadline=str(item.get("deadline") or ""),
                            )
                        )
                return proxies
        
        # 处理直接的 JSON 数组
        if isinstance(payload, list):
            proxies = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                ip = str(item.get("ip") or "").strip()
                port = str(item.get("port") or "").strip()
                if ip and port:
                    proxies.append(
                        ProxyCredential(
                            ip=ip,
                            port=port,
                            user=str(item.get("user") or ""),
                            pwd=str(item.get("pwd") or ""),
                            deadline=str(item.get("deadline") or ""),
                        )
                    )
            return proxies
        
        return []

    def fetch(self) -> list[ProxyCredential]:
        if not self.config.authkey:
            raise RuntimeError("代理池已启用，但 config.toml 里的 proxy.authkey 为空")
        response = self.session.get(self.config.endpoint, params=self.build_params(), timeout=self.config.request_timeout)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        payload: Any = response.json() if "json" in content_type else response.text
        proxies = self.parse_payload(payload)
        if not proxies:
            raise RuntimeError("代理 API 未返回可用代理")
        return proxies


class ProxyPool:
    def __init__(self, config: ProxyConfig, provider: ProxyProvider | None = None) -> None:
        self.config = config
        self.provider = provider or ProxyProvider(config)
        self._lock = threading.Lock()
        self._proxies: list[ProxyCredential] = []
        self._rotator = cycle(())

    def refresh(self) -> None:
        proxies = self.provider.fetch()
        with self._lock:
            self._proxies = proxies
            self._rotator = cycle(self._proxies)

    def next_proxy(self) -> ProxyCredential | None:
        if not self.config.enabled:
            return None
        with self._lock:
            needs_refresh = len(self._proxies) <= self.config.refresh_threshold
        if needs_refresh:
            self.refresh()
        with self._lock:
            return next(self._rotator)

    def requests_proxy(self) -> dict[str, str] | None:
        proxy = self.next_proxy()
        if not proxy:
            return None
        return proxy_to_requests_dict(proxy, self.config.scheme)
