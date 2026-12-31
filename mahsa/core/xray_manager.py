"""Mahsa Xray-core & sidecar protocol process manager, downloader, logcat, and live stats."""

from __future__ import annotations

import collections
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import threading
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import requests

from mahsa.constants import (
    DEFAULT_API_PORT,
    MAHSA_XRAY_RELEASES_API,
    ProtocolType,
)
from mahsa.core.config_builder import build_xray_config
from mahsa.models import ServerProfile
from mahsa.storage import StorageManager


@dataclass
class TrafficStats:
    proxy_up_bps: float = 0.0
    proxy_down_bps: float = 0.0
    direct_up_bps: float = 0.0
    direct_down_bps: float = 0.0
    proxy_up_total: int = 0
    proxy_down_total: int = 0


def detect_xray_asset_name() -> str:
    sys_name = sys.platform
    mach = platform.machine().lower()
    is_arm64 = any(x in mach for x in ("arm64", "aarch64"))
    is_32 = mach in ("i386", "i686", "x86")
    if sys_name == "win32":
        if is_arm64:
            return "Xray-windows-arm64-v8a.zip"
        return "Xray-windows-32.zip" if is_32 else "Xray-windows-64.zip"
    if sys_name == "darwin":
        return "Xray-macos-arm64-v8a.zip" if is_arm64 else "Xray-macos-64.zip"
    if is_arm64:
        return "Xray-linux-arm64-v8a.zip"
    return "Xray-linux-32.zip" if is_32 else "Xray-linux-64.zip"


def format_speed(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"


class CoreManager:
    """Manages Mahsa Xray-core and sidecar protocol binaries, logs, and live traffic stats."""

    def __init__(self, storage: StorageManager) -> None:
        self.storage = storage
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._stats_thread: threading.Thread | None = None
        self._log_thread: threading.Thread | None = None
        self._logs: collections.deque[str] = collections.deque(maxlen=2000)
        self._log_listeners: list[Callable[[str], None]] = []
        self._stats_listeners: list[Callable[[TrafficStats], None]] = []
        self.current_profile: ServerProfile | None = None
        self.stats = TrafficStats()

    def add_log_listener(self, cb: Callable[[str], None]) -> None:
        self._log_listeners.append(cb)

    def add_stats_listener(self, cb: Callable[[TrafficStats], None]) -> None:
        self._stats_listeners.append(cb)

    def emit_log(self, line: str) -> None:
        ts = time.strftime("%H:%M:%S")
        msg = f"[{ts}] {line.rstrip()}"
        self._logs.append(msg)
        for cb in list(self._log_listeners):
            try:
                cb(msg)
            except Exception:
                pass

    def get_logs(self) -> list[str]:
        return list(self._logs)

    def clear_logs(self) -> None:
        self._logs.clear()

    def get_xray_binary(self) -> Path | None:
        custom = self.storage.settings.custom_xray_path.strip()
        if custom and Path(custom).is_file():
            return Path(custom)
        exe_name = "xray.exe" if sys.platform == "win32" else "xray"
        local = self.storage.bin_dir / exe_name
        if local.is_file():
            return local
        in_path = shutil.which(exe_name)
        if in_path:
            return Path(in_path)
        return None

    def get_xray_version(self) -> str:
        binary = self.get_xray_binary()
        if not binary:
            return "Not installed"
        try:
            creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            out = subprocess.check_output(
                [str(binary), "version"],
                stderr=subprocess.STDOUT,
                text=True,
                timeout=5,
                creationflags=creation,
            )
            first = out.strip().splitlines()[0] if out.strip() else "Installed"
            return first
        except Exception as exc:
            return f"Error: {exc}"

    def download_mahsa_xray(
        self,
        progress_cb: Callable[[int, str], None] | None = None,
        http_proxy_port: int | None = None,
    ) -> Path:
        asset_name = detect_xray_asset_name()
        proxies = (
            {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
            if http_proxy_port
            else None
        )
        if progress_cb:
            progress_cb(5, f"Fetching Mahsa Xray-core release metadata ({asset_name})...")
        resp = requests.get(
            MAHSA_XRAY_RELEASES_API,
            timeout=(10, 25),
            proxies=proxies,
            headers={"User-Agent": "MahsaNG-Desktop"},
        )
        resp.raise_for_status()
        release = resp.json()
        tag = release.get("tag_name", "latest")
        download_url = ""
        for asset in release.get("assets", []):
            if asset.get("name") == asset_name:
                download_url = asset.get("browser_download_url", "")
                break
        if not download_url:
            raise RuntimeError(f"Asset {asset_name} not found in release {tag}.")

        zip_path = self.storage.bin_dir / asset_name
        if progress_cb:
            progress_cb(12, f"Downloading {asset_name} ({tag})...")
        with requests.get(
            download_url,
            stream=True,
            timeout=(10, 60),
            proxies=proxies,
            headers={"User-Agent": "MahsaNG-Desktop"},
        ) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length") or 0)
            written = 0
            last_report = 0.0
            with open(zip_path, "wb") as fh:
                for chunk in r.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    fh.write(chunk)
                    written += len(chunk)
                    now = time.monotonic()
                    if progress_cb and (now - last_report >= 0.12 or (total and written >= total)):
                        last_report = now
                        if total > 0:
                            pct = 12 + int((written / total) * 76)
                            progress_cb(
                                min(pct, 88),
                                f"Downloading {asset_name}... {written / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB",
                            )
                        else:
                            progress_cb(50, f"Downloading {asset_name}... {written / (1024 * 1024):.1f} MB")

        if progress_cb:
            progress_cb(90, "Extracting Mahsa Xray-core & Geo assets...")
        exe_name = "xray.exe" if sys.platform == "win32" else "xray"
        target_bin = self.storage.bin_dir / exe_name
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                base = Path(member).name
                if base == exe_name:
                    with zf.open(member) as src, open(target_bin, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                elif base in ("geoip.dat", "geosite.dat"):
                    geo_dst = self.storage.assets_dir / base
                    with zf.open(member) as src, open(geo_dst, "wb") as dst:
                        shutil.copyfileobj(src, dst)

        zip_path.unlink(missing_ok=True)
        if sys.platform != "win32" and target_bin.exists():
            target_bin.chmod(target_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if progress_cb:
            progress_cb(100, f"Installed Mahsa Xray-core {tag}")
        self.emit_log(f"Installed Mahsa Xray-core ({tag}) -> {target_bin}")
        return target_bin

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def _build_sidecar_command(self, profile: ServerProfile) -> tuple[list[str], Path | None]:
        """Prepare CLI command and optional config file for non-Xray sidecar protocols."""
        proto = profile.protocol_enum
        s = self.storage.settings
        custom_map = s.custom_sidecar_paths or {}
        ext = ".exe" if sys.platform == "win32" else ""

        default_bins = {
            ProtocolType.HYSTERIA2: f"hysteria{ext}",
            ProtocolType.PSIPHON: f"psiphon-tunnel-core{ext}",
            ProtocolType.MASQUE: f"usque{ext}",
            ProtocolType.DNSTT: f"dnstt-client{ext}",
            ProtocolType.MASTERDNS: f"masterdns{ext}",
            ProtocolType.FLOWDRIVER: f"flowdriver{ext}",
            ProtocolType.GOOSERELAY: f"gooserelay{ext}",
            ProtocolType.SKIRK: f"skirk{ext}",
        }
        bin_name = default_bins.get(proto, f"{proto.value}{ext}")
        bin_path_str = custom_map.get(proto.value) or str(self.storage.bin_dir / bin_name)
        bin_path = Path(bin_path_str)
        if not bin_path.is_file():
            found = shutil.which(bin_name)
            if found:
                bin_path = Path(found)
            else:
                raise FileNotFoundError(
                    f"Sidecar binary '{bin_name}' for {proto.label} not found. "
                    f"Place it in {self.storage.bin_dir} or configure its path in Settings."
                )

        if proto == ProtocolType.HYSTERIA2:
            cfg = {
                "server": f"{profile.address}:{profile.port}",
                "auth": profile.password,
                "tls": {"sni": profile.sni or profile.address, "insecure": profile.allow_insecure},
                "socks5": {"listen": f"127.0.0.1:{s.socks_port}"},
                "http": {"listen": f"127.0.0.1:{s.http_port}"},
            }
            if profile.extra.get("obfs"):
                cfg["obfs"] = {
                    "type": profile.extra["obfs"],
                    "salamander": {"password": profile.extra.get("obfs_password", "")},
                }
            cfg_file = self.storage.runtime_dir / "hysteria2_config.json"
            cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            return [str(bin_path), "client", "-c", str(cfg_file)], cfg_file

        if proto == ProtocolType.PSIPHON:
            psi = s.psiphon
            cfg = {
                "LocalSocksProxyPort": psi.socks_port or s.socks_port,
                "LocalHttpProxyPort": psi.http_port or s.http_port,
                "EgressRegion": "" if psi.country_code == "Auto" else psi.country_code,
                "TunnelProtocol": "" if psi.protocol == "auto" else psi.protocol,
            }
            cfg_file = self.storage.runtime_dir / "psiphon_config.json"
            cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            return [str(bin_path), "-config", str(cfg_file)], cfg_file

        if proto == ProtocolType.DNSTT:
            dns_proto = str(profile.extra.get("dns_protocol", "udp")).lower()
            dns_ip = str(profile.extra.get("dns_ip", profile.address or "8.8.8.8"))
            dns_port = str(profile.extra.get("dns_port", profile.port or 53))
            domain = str(profile.extra.get("dns_domain", ""))
            pubkey = profile.public_key or str(profile.extra.get("dns_pubkey", ""))
            flag = "-doh" if dns_proto == "doh" else ("-dot" if dns_proto == "dot" else "-udp")
            target = dns_ip if dns_proto == "doh" else f"{dns_ip}:{dns_port}"
            return [str(bin_path), flag, target, "-pubkey", pubkey, domain, f"127.0.0.1:{s.socks_port}"], None

        # Generic sidecar JSON config invocation (MASQUE, MasterDNS, FlowDriver, GooseRelay, Skirk)
        cfg_file = self.storage.runtime_dir / f"{proto.value}_config.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "profile": profile.to_dict(),
                    "socks_port": s.socks_port,
                    "http_port": s.http_port,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return [str(bin_path), "-c", str(cfg_file)], cfg_file

    def start(self, profile: ServerProfile) -> None:
        self.stop()
        env = os.environ.copy()
        env["XRAY_LOCATION_ASSET"] = str(self.storage.assets_dir)

        if profile.protocol_enum.is_xray_native:
            xray = self.get_xray_binary()
            if not xray:
                raise FileNotFoundError(
                    "Mahsa Xray-core binary is not installed yet. Open 'Update GFW Params & Core' to download it."
                )
            cfg = build_xray_config(
                profile,
                self.storage.settings,
                self.storage.routing,
                self.storage.warp,
                all_servers=self.storage.servers,
                assets_dir=self.storage.assets_dir,
            )
            cfg_path = self.storage.runtime_dir / "active_xray_config.json"
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            cmd = [str(xray), "run", "-c", str(cfg_path)]
        else:
            cmd, _ = self._build_sidecar_command(profile)

        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.emit_log(f"Starting {profile.protocol_enum.label}: {profile.remarks} ({profile.endpoint_display()})")
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creation,
        )
        with self._lock:
            self._proc = proc
            self.current_profile = profile
            self._stop_event.clear()
            self.stats = TrafficStats()

        self._log_thread = threading.Thread(target=self._read_logs, args=(proc,), daemon=True)
        self._log_thread.start()

        # Verify process does not immediately crash on startup (e.g. invalid config or port in use)
        deadline = time.monotonic() + 0.35
        while time.monotonic() < deadline:
            code = proc.poll()
            if code is not None:
                time.sleep(0.05)
                recent = "\n".join(list(self._logs)[-5:])
                self.stop()
                raise RuntimeError(f"Core exited immediately (code {code}):\n{recent}")
            time.sleep(0.05)

        if profile.protocol_enum.is_xray_native and self.storage.settings.speed_enabled:
            self._stats_thread = threading.Thread(target=self._poll_stats_loop, daemon=True)
            self._stats_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        with self._lock:
            proc = self._proc
            self._proc = None
            self.current_profile = None
        if proc is not None:
            pid = proc.pid
            try:
                proc.terminate()
                proc.wait(timeout=0.8)
            except Exception:
                if sys.platform == "win32":
                    try:
                        subprocess.run(
                            ["taskkill", "/F", "/T", "/PID", str(pid)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=2,
                            creationflags=subprocess.CREATE_NO_WINDOW,
                        )
                    except Exception:
                        pass
                try:
                    proc.kill()
                    proc.wait(timeout=1.0)
                except Exception:
                    pass
            self.emit_log("Core process stopped.")
        self.stats = TrafficStats()
        for cb in list(self._stats_listeners):
            try:
                cb(self.stats)
            except Exception:
                pass

    def _read_logs(self, proc: subprocess.Popen[str]) -> None:
        if not proc.stdout:
            return
        try:
            for line in proc.stdout:
                if line:
                    self.emit_log(line)
        except Exception:
            pass

    def _poll_stats_loop(self) -> None:
        xray = self.get_xray_binary()
        if not xray:
            return
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        last_time = time.monotonic()
        while not self._stop_event.wait(1.0):
            if not self.is_running:
                break
            try:
                out = subprocess.check_output(
                    [str(xray), "api", "statsquery", f"--server=127.0.0.1:{DEFAULT_API_PORT}", "-reset"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=2,
                    creationflags=creation,
                )
                now = time.monotonic()
                dt = max(0.2, now - last_time)
                last_time = now
                data = json.loads(out) if out.strip().startswith("{") else {}
                p_up = p_down = d_up = d_down = 0
                for item in data.get("stat", []):
                    name = str(item.get("name", ""))
                    val = int(item.get("value", 0) or 0)
                    if "outbound>>>proxy>>>traffic>>>uplink" in name:
                        p_up = val
                    elif "outbound>>>proxy>>>traffic>>>downlink" in name:
                        p_down = val
                    elif "outbound>>>direct>>>traffic>>>uplink" in name:
                        d_up = val
                    elif "outbound>>>direct>>>traffic>>>downlink" in name:
                        d_down = val
                self.stats.proxy_up_bps = p_up / dt
                self.stats.proxy_down_bps = p_down / dt
                self.stats.direct_up_bps = d_up / dt
                self.stats.direct_down_bps = d_down / dt
                self.stats.proxy_up_total += p_up
                self.stats.proxy_down_total += p_down
                for cb in list(self._stats_listeners):
                    try:
                        cb(self.stats)
                    except Exception:
                        pass
            except Exception:
                pass
