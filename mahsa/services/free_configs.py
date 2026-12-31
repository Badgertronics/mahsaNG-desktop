"""Free Configs fetcher, EMS/Tunnel config builder, and Rotating Configs auto-failover engine."""

from __future__ import annotations

import threading
import time
from typing import Callable

import requests

from mahsa.constants import DEFAULT_FREE_CONFIG_SOURCES, ISP_PRESETS, ProtocolType
from mahsa.models import ServerProfile, SubscriptionItem
from mahsa.parsers.uri_parser import parse_batch
from mahsa.storage import StorageManager


def fetch_free_configs(
    urls: list[str] | None = None,
    *,
    protocols_filter: set[str] | None = None,
    isp: str = "mci",
    apply_isp_fragment: bool = True,
    max_configs: int = 0,
    http_proxy_port: int | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
) -> list[ServerProfile]:
    """Fetch free community/Mahsa-compatible configs. max_configs=0 means unlimited (all configs)."""
    source_urls = [u.strip() for u in (urls or [s["url"] for s in DEFAULT_FREE_CONFIG_SOURCES if s.get("enabled") and s.get("url")]) if u.strip()]
    proxies = (
        {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
        if http_proxy_port
        else None
    )

    collected: list[ServerProfile] = []
    seen: set[str] = set()
    preset = ISP_PRESETS.get(isp, ISP_PRESETS["other"])
    total_sources = max(1, len(source_urls))

    for idx, url in enumerate(source_urls, start=1):
        if progress_cb:
            short = url.rsplit("/", 1)[-1] or url
            progress_cb(int(((idx - 1) / total_sources) * 95), f"Fetching ({idx}/{total_sources}): {short} [{len(collected)} configs]...")
        try:
            resp = requests.get(
                url,
                timeout=(8, 20),
                proxies=proxies,
                headers={"User-Agent": "MahsaNG-Desktop/1.0"},
            )
            if not resp.ok:
                continue
            batch = parse_batch(resp.text)
            for p in batch:
                if protocols_filter and p.protocol not in protocols_filter:
                    continue
                k = p.dedupe_key()
                if k in seen:
                    continue
                seen.add(k)
                if apply_isp_fragment and p.tls in ("tls", "reality"):
                    p.fragment_override = {
                        "mode": "tls",
                        "packets": str(preset["packets"]),
                        "length": str(preset["length"]),
                        "interval": str(preset["interval"]),
                    }
                collected.append(p)
                if max_configs > 0 and len(collected) >= max_configs:
                    if progress_cb:
                        progress_cb(100, f"Fetched {len(collected)} configs (limit reached).")
                    return collected
        except Exception:
            continue
    if progress_cb:
        progress_cb(100, f"Done: {len(collected)} unique configs fetched.")
    return collected


def ensure_free_subscription(storage: StorageManager, name: str = "Mahsa Free Pool") -> SubscriptionItem:
    for sub in storage.subscriptions:
        if sub.remarks == name:
            return sub
    sub = SubscriptionItem(remarks=name, url="", enabled=True)
    return storage.add_subscription(sub)


def build_chain_profile(remarks: str, hop_ids: list[str]) -> ServerProfile:
    return ServerProfile(
        protocol=ProtocolType.CHAIN.value,
        remarks=remarks or "Chain Tunnel",
        chain_ids=list(hop_ids),
    )


class RotatingConfigEngine:
    """Monitors active proxy health and automatically rotates to the next working config on failure or schedule."""

    def __init__(
        self,
        storage: StorageManager,
        check_health_fn: Callable[[], int],
        switch_server_fn: Callable[[ServerProfile], None],
        log_fn: Callable[[str], None] | None = None,
    ) -> None:
        self.storage = storage
        self.check_health_fn = check_health_fn
        self.switch_server_fn = switch_server_fn
        self.log_fn = log_fn or (lambda _msg: None)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._consecutive_failures = 0
        self._last_rotation_ts = time.monotonic()

    def get_pool(self) -> list[ServerProfile]:
        rot = self.storage.settings.rotating
        if rot.subscription_id:
            pool = [s for s in self.storage.servers if s.subscription_id == rot.subscription_id]
        else:
            pool = list(self.storage.servers)
        # Prefer tested working servers first, then untested
        pool.sort(key=lambda s: (0 if s.latency_ms > 0 else (1 if s.latency_ms == 0 else 2), s.latency_ms))
        return pool

    def pick_next_server(self, current_id: str) -> ServerProfile | None:
        pool = self.get_pool()
        if not pool:
            return None
        if len(pool) == 1:
            return pool[0]
        for idx, srv in enumerate(pool):
            if srv.id == current_id:
                return pool[(idx + 1) % len(pool)]
        return pool[0]

    def rotate_now(self, reason: str = "manual") -> ServerProfile | None:
        current_id = self.storage.settings.selected_server_id
        nxt = self.pick_next_server(current_id)
        if not nxt:
            self.log_fn("Rotating Configs: pool is empty.")
            return None
        self._last_rotation_ts = time.monotonic()
        self._consecutive_failures = 0
        self.log_fn(f"Rotating Configs ({reason}): switching to {nxt.remarks} ({nxt.endpoint_display()})")
        self.switch_server_fn(nxt)
        return nxt

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._last_rotation_ts = time.monotonic()
        self._consecutive_failures = 0
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._thread = None

    def _run_loop(self) -> None:
        while not self._stop_event.wait(5.0):
            rot = self.storage.settings.rotating
            if not rot.enabled:
                continue
            now = time.monotonic()
            # Scheduled rotation
            if rot.interval_minutes > 0 and (now - self._last_rotation_ts) >= rot.interval_minutes * 60:
                self.rotate_now("scheduled")
                continue
            # Failover health check
            if rot.failover_enabled:
                delay = self.check_health_fn()
                if delay <= 0:
                    self._consecutive_failures += 1
                    if self._consecutive_failures >= max(1, rot.max_failures):
                        self.rotate_now("failover")
                else:
                    self._consecutive_failures = 0
                self._stop_event.wait(max(5, rot.check_interval_seconds))
