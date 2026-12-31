"""Telegram MTProto & SOCKS proxy fetcher, latency tester, and tg:// link generator."""

from __future__ import annotations

import concurrent.futures
import socket
import time
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, urlparse

import requests

from mahsa.constants import DEFAULT_TELEGRAM_PROXY_SOURCES


@dataclass
class TelegramProxy:
    host: str
    port: int
    secret: str
    country: str = ""
    latency_ms: int = -1

    @property
    def tg_link(self) -> str:
        return f"tg://proxy?server={quote(self.host)}&port={self.port}&secret={quote(self.secret)}"

    @property
    def https_link(self) -> str:
        return f"https://t.me/proxy?server={quote(self.host)}&port={self.port}&secret={quote(self.secret)}"


def local_socks_tg_link(port: int = 10808, host: str = "127.0.0.1") -> str:
    return f"tg://socks?server={host}&port={port}"


def _parse_proxy_line(line: str) -> TelegramProxy | None:
    s = line.strip()
    if not s:
        return None
    if s.startswith(("tg://", "https://t.me/proxy", "http://t.me/proxy")):
        parsed = urlparse(s)
        qs = parse_qs(parsed.query)
        host = (qs.get("server") or [""])[0]
        port_s = (qs.get("port") or ["443"])[0]
        secret = (qs.get("secret") or [""])[0]
        if host and secret:
            try:
                return TelegramProxy(host=host, port=int(port_s), secret=secret)
            except ValueError:
                return None
    parts = s.split(":")
    if len(parts) >= 3:
        try:
            return TelegramProxy(host=parts[0], port=int(parts[1]), secret=parts[2])
        except ValueError:
            return None
    return None


def fetch_telegram_proxies(
    sources: list[str] | None = None,
    *,
    http_proxy_port: int | None = None,
    max_items: int = 60,
) -> list[TelegramProxy]:
    urls = sources or DEFAULT_TELEGRAM_PROXY_SOURCES
    proxies_arg = (
        {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
        if http_proxy_port
        else None
    )
    found: list[TelegramProxy] = []
    seen: set[tuple[str, int, str]] = set()

    for url in urls:
        try:
            r = requests.get(url, timeout=12, proxies=proxies_arg, headers={"User-Agent": "MahsaNG-Desktop"})
            if not r.ok:
                continue
            text = r.text.strip()
            if text.startswith("["):
                arr = r.json()
                for item in arr:
                    if not isinstance(item, dict):
                        continue
                    host = str(item.get("host") or item.get("server") or "")
                    port = int(item.get("port") or 443)
                    secret = str(item.get("secret") or "")
                    country = str(item.get("country") or "")
                    if host and secret and (host, port, secret) not in seen:
                        seen.add((host, port, secret))
                        found.append(TelegramProxy(host=host, port=port, secret=secret, country=country))
            else:
                for line in text.splitlines():
                    p = _parse_proxy_line(line)
                    if p and (p.host, p.port, p.secret) not in seen:
                        seen.add((p.host, p.port, p.secret))
                        found.append(p)
            if len(found) >= max_items:
                break
        except Exception:
            continue
    return found[:max_items]


def ping_telegram_proxies(proxies: list[TelegramProxy], timeout: float = 2.5, max_workers: int = 20) -> list[TelegramProxy]:
    def _test_one(p: TelegramProxy) -> TelegramProxy:
        start = time.perf_counter()
        try:
            with socket.create_connection((p.host, p.port), timeout=timeout):
                p.latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        except Exception:
            p.latency_ms = -1
        return p

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(pool.map(_test_one, proxies))
    results.sort(key=lambda x: (0 if x.latency_ms > 0 else 1, x.latency_ms if x.latency_ms > 0 else 999999))
    return results
