"""Subscription fetcher and updater."""

from __future__ import annotations

import re
import time

import requests

from mahsa.models import ServerProfile, SubscriptionItem
from mahsa.parsers.uri_parser import parse_batch
from mahsa.storage import StorageManager


def fetch_subscription_profiles(
    sub: SubscriptionItem,
    *,
    http_proxy_port: int | None = None,
    timeout: float = 20.0,
) -> list[ServerProfile]:
    if not sub.url.strip():
        return []
    proxies = (
        {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
        if http_proxy_port
        else None
    )
    resp = requests.get(
        sub.url.strip(),
        timeout=timeout,
        proxies=proxies,
        headers={"User-Agent": "v2rayNG/1.8.5 MahsaNG-Desktop/1.0"},
    )
    resp.raise_for_status()
    profiles = parse_batch(resp.text)

    if sub.filter_regex.strip():
        try:
            pattern = re.compile(sub.filter_regex.strip(), re.IGNORECASE)
            profiles = [p for p in profiles if pattern.search(f"{p.remarks} {p.address} {p.protocol}")]
        except re.error:
            pass

    for p in profiles:
        p.subscription_id = sub.id
    return profiles


def update_subscription(
    storage: StorageManager,
    sub: SubscriptionItem,
    *,
    http_proxy_port: int | None = None,
) -> int:
    profiles = fetch_subscription_profiles(sub, http_proxy_port=http_proxy_port)
    count = storage.replace_subscription_servers(sub.id, profiles)
    sub.last_updated = int(time.time() * 1000)
    storage.update_subscription(sub)
    return count


def update_all_subscriptions(
    storage: StorageManager,
    *,
    http_proxy_port: int | None = None,
) -> dict[str, int | str]:
    results: dict[str, int | str] = {}
    for sub in storage.subscriptions:
        if not sub.enabled:
            continue
        try:
            results[sub.remarks] = update_subscription(storage, sub, http_proxy_port=http_proxy_port)
        except Exception as exc:
            results[sub.remarks] = f"Error: {exc}"
    return results
