"""Atomic persistent storage for MahsaNG Desktop."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from mahsa.models import (
    AppSettings,
    RoutingConfig,
    ServerProfile,
    SubscriptionItem,
    WarpProfile,
)


def get_default_data_dir() -> Path:
    env_override = os.environ.get("MAHSANG_DATA_DIR")
    if env_override:
        return Path(env_override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "MahsaNG-Desktop"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "mahsaNG-desktop"


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


class StorageManager:
    """Manages servers, subscriptions, settings, routing, WARP profile, and runtime paths."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else get_default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir = self.data_dir / "assets"
        self.bin_dir = self.data_dir / "bin"
        self.runtime_dir = self.data_dir / "runtime"
        for d in (self.assets_dir, self.bin_dir, self.runtime_dir):
            d.mkdir(parents=True, exist_ok=True)

        self._servers_path = self.data_dir / "servers.json"
        self._subs_path = self.data_dir / "subscriptions.json"
        self._settings_path = self.data_dir / "settings.json"
        self._routing_path = self.data_dir / "routing.json"
        self._warp_path = self.data_dir / "warp.json"

        self.servers: list[ServerProfile] = []
        self._server_index: dict[str, ServerProfile] = {}
        self.subscriptions: list[SubscriptionItem] = []
        self.settings: AppSettings = AppSettings()
        self.routing: RoutingConfig = RoutingConfig()
        self.warp: WarpProfile = WarpProfile()
        self.load_all()

    def _rebuild_index(self) -> None:
        self._server_index = {s.id: s for s in self.servers}

    def load_all(self) -> None:
        raw_servers = _read_json(self._servers_path, [])
        self.servers = [ServerProfile.from_dict(s) for s in raw_servers if isinstance(s, dict)]
        self._rebuild_index()

        raw_subs = _read_json(self._subs_path, [])
        self.subscriptions = [SubscriptionItem.from_dict(s) for s in raw_subs if isinstance(s, dict)]

        self.settings = AppSettings.from_dict(_read_json(self._settings_path, None))
        self.routing = RoutingConfig.from_dict(_read_json(self._routing_path, None))
        self.warp = WarpProfile.from_dict(_read_json(self._warp_path, None))

    def save_servers(self) -> None:
        self._rebuild_index()
        _atomic_write_json(self._servers_path, [s.to_dict() for s in self.servers])

    def save_subscriptions(self) -> None:
        _atomic_write_json(self._subs_path, [s.to_dict() for s in self.subscriptions])

    def save_settings(self) -> None:
        _atomic_write_json(self._settings_path, self.settings.to_dict())

    def save_routing(self) -> None:
        _atomic_write_json(self._routing_path, self.routing.to_dict())

    def save_warp(self) -> None:
        _atomic_write_json(self._warp_path, self.warp.to_dict())

    def save_all(self) -> None:
        self.save_servers()
        self.save_subscriptions()
        self.save_settings()
        self.save_routing()
        self.save_warp()

    # ---- Server helpers ----

    def get_server(self, server_id: str) -> ServerProfile | None:
        found = self._server_index.get(server_id)
        if found is not None:
            return found
        if len(self._server_index) != len(self.servers):
            self._rebuild_index()
            return self._server_index.get(server_id)
        return None

    def get_servers_by_ids(self, server_ids: list[str]) -> list[ServerProfile]:
        if len(self._server_index) != len(self.servers):
            self._rebuild_index()
        idx = self._server_index
        return [idx[sid] for sid in server_ids if sid in idx]

    def get_selected_server(self) -> ServerProfile | None:
        if self.settings.selected_server_id:
            found = self.get_server(self.settings.selected_server_id)
            if found:
                return found
        return self.servers[0] if self.servers else None

    def set_selected_server(self, server_id: str) -> None:
        self.settings.selected_server_id = server_id
        self.save_settings()

    def add_server(self, server: ServerProfile, select: bool = False) -> ServerProfile:
        self.servers.append(server)
        if select or not self.settings.selected_server_id:
            self.settings.selected_server_id = server.id
            self.save_settings()
        self.save_servers()
        return server

    def add_servers(self, servers: list[ServerProfile]) -> int:
        if not servers:
            return 0
        self.servers.extend(servers)
        if not self.settings.selected_server_id and self.servers:
            self.settings.selected_server_id = self.servers[0].id
            self.save_settings()
        self.save_servers()
        return len(servers)

    def update_server(self, server: ServerProfile) -> bool:
        for idx, existing in enumerate(self.servers):
            if existing.id == server.id:
                self.servers[idx] = server
                self.save_servers()
                return True
        return False

    def delete_server(self, server_id: str) -> bool:
        before = len(self.servers)
        self.servers = [s for s in self.servers if s.id != server_id]
        if len(self.servers) != before:
            if self.settings.selected_server_id == server_id:
                self.settings.selected_server_id = self.servers[0].id if self.servers else ""
                self.save_settings()
            self.save_servers()
            return True
        return False

    def delete_all_servers(self, subscription_id: str | None = None) -> int:
        before = len(self.servers)
        if subscription_id is None:
            self.servers = []
        else:
            self.servers = [s for s in self.servers if s.subscription_id != subscription_id]
        removed = before - len(self.servers)
        if removed:
            if not self.get_server(self.settings.selected_server_id):
                self.settings.selected_server_id = self.servers[0].id if self.servers else ""
                self.save_settings()
            self.save_servers()
        return removed

    def delete_duplicate_servers(self) -> int:
        seen: set[str] = set()
        unique: list[ServerProfile] = []
        for s in self.servers:
            key = s.dedupe_key()
            if key not in seen:
                seen.add(key)
                unique.append(s)
        removed = len(self.servers) - len(unique)
        if removed:
            self.servers = unique
            self.save_servers()
        return removed

    def delete_invalid_servers(self) -> int:
        before = len(self.servers)
        self.servers = [s for s in self.servers if s.latency_ms >= 0]
        removed = before - len(self.servers)
        if removed:
            if not self.get_server(self.settings.selected_server_id):
                self.settings.selected_server_id = self.servers[0].id if self.servers else ""
                self.save_settings()
            self.save_servers()
        return removed

    def sort_servers_by_latency(self) -> None:
        def _key(s: ServerProfile) -> tuple[int, int]:
            if s.latency_ms > 0:
                return (0, s.latency_ms)
            if s.latency_ms == 0:
                return (1, 999999)
            return (2, 999999)

        self.servers.sort(key=_key)
        self.save_servers()

    def reorder_server(self, from_index: int, to_index: int) -> None:
        if 0 <= from_index < len(self.servers) and 0 <= to_index < len(self.servers):
            item = self.servers.pop(from_index)
            self.servers.insert(to_index, item)
            self.save_servers()

    def replace_subscription_servers(self, subscription_id: str, new_servers: list[ServerProfile]) -> int:
        selected = self.get_selected_server()
        old_endpoint = (selected.address, selected.port) if selected and selected.subscription_id == subscription_id else None

        kept = [s for s in self.servers if s.subscription_id != subscription_id]
        for s in new_servers:
            s.subscription_id = subscription_id
        self.servers = kept + new_servers

        if old_endpoint:
            for s in new_servers:
                if (s.address, s.port) == old_endpoint:
                    self.settings.selected_server_id = s.id
                    self.save_settings()
                    break
        elif not self.get_server(self.settings.selected_server_id) and self.servers:
            self.settings.selected_server_id = self.servers[0].id
            self.save_settings()

        self.save_servers()
        return len(new_servers)

    def filter_servers(
        self,
        *,
        query: str = "",
        subscription_id: str | None = None,
        protocols: set[str] | None = None,
        only_tested_ok: bool = False,
    ) -> list[ServerProfile]:
        q = query.strip().lower()
        results: list[ServerProfile] = []
        for s in self.servers:
            if subscription_id is not None and s.subscription_id != subscription_id:
                continue
            if protocols and s.protocol not in protocols:
                continue
            if only_tested_ok and s.latency_ms <= 0:
                continue
            if q:
                hay = f"{s.remarks} {s.address} {s.port} {s.protocol} {s.sni}".lower()
                if q not in hay:
                    continue
            results.append(s)
        return results

    # ---- Subscription helpers ----

    def add_subscription(self, sub: SubscriptionItem) -> SubscriptionItem:
        self.subscriptions.append(sub)
        self.save_subscriptions()
        return sub

    def update_subscription(self, sub: SubscriptionItem) -> bool:
        for idx, existing in enumerate(self.subscriptions):
            if existing.id == sub.id:
                self.subscriptions[idx] = sub
                self.save_subscriptions()
                return True
        return False

    def delete_subscription(self, sub_id: str, remove_servers: bool = True) -> bool:
        before = len(self.subscriptions)
        self.subscriptions = [s for s in self.subscriptions if s.id != sub_id]
        if len(self.subscriptions) != before:
            self.save_subscriptions()
            if remove_servers:
                self.delete_all_servers(subscription_id=sub_id)
            return True
        return False
