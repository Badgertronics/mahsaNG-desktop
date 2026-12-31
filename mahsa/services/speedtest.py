"""TCP ping, Xray Real Delay ping (generate_204), and Upload/Download Speed Test."""

from __future__ import annotations

import concurrent.futures
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from mahsa.core.config_builder import build_xray_config
from mahsa.models import ServerProfile
from mahsa.storage import StorageManager


@dataclass
class SpeedTestResult:
    download_mbps: float = 0.0
    upload_mbps: float = 0.0
    download_elapsed_s: float = 0.0
    upload_elapsed_s: float = 0.0
    error: str = ""


def tcping_once(host: str, port: int, timeout: float = 3.0) -> int:
    if not host or not port:
        return -1
    start = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return max(1, int((time.perf_counter() - start) * 1000))
    except Exception:
        return -1


def tcping(host: str, port: int, attempts: int = 2, timeout: float = 3.0) -> int:
    best = -1
    for _ in range(max(1, attempts)):
        ms = tcping_once(host, port, timeout=timeout)
        if ms > 0 and (best == -1 or ms < best):
            best = ms
    return best


def batch_tcping(
    servers: list[ServerProfile],
    *,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[ServerProfile, int], None] | None = None,
    max_workers: int = 24,
) -> dict[str, int]:
    results: dict[str, int] = {}

    def _run(srv: ServerProfile) -> tuple[ServerProfile, int]:
        if cancel_event and cancel_event.is_set():
            return srv, srv.latency_ms
        ms = tcping(srv.address, srv.port)
        srv.latency_ms = ms
        if progress_cb:
            progress_cb(srv, ms)
        return srv, ms

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        for srv, ms in pool.map(_run, servers):
            results[srv.id] = ms
    return results


def test_http_delay(
    http_port: int,
    test_url: str = "https://www.google.com/generate_204",
    timeout: float = 8.0,
) -> int:
    proxies = {
        "http": f"http://127.0.0.1:{http_port}",
        "https": f"http://127.0.0.1:{http_port}",
    }
    start = time.perf_counter()
    try:
        r = requests.get(test_url, proxies=proxies, timeout=timeout, allow_redirects=False)
        elapsed = max(1, int((time.perf_counter() - start) * 1000))
        if r.status_code in (200, 204):
            return elapsed
        return -1
    except Exception:
        return -1


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def real_ping_profile(
    storage: StorageManager,
    xray_binary: Path,
    profile: ServerProfile,
    *,
    test_url: str = "https://www.google.com/generate_204",
    timeout: float = 8.0,
) -> int:
    """Measure real outbound HTTP delay through an isolated ephemeral Xray-core process."""
    if not profile.protocol_enum.is_xray_native:
        return tcping(profile.address, profile.port)

    socks_p = _pick_free_port()
    http_p = _pick_free_port()
    cfg = build_xray_config(
        profile,
        storage.settings,
        storage.routing,
        storage.warp,
        all_servers=storage.servers,
        socks_port=socks_p,
        http_port=http_p,
        api_port=None,
        enable_stats=False,
        assets_dir=storage.assets_dir,
    )

    tmp_file = None
    proc = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(cfg, fh)
            tmp_file = fh.name

        env = os.environ.copy()
        env["XRAY_LOCATION_ASSET"] = str(storage.assets_dir)
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(
            [str(xray_binary), "run", "-c", tmp_file],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            creationflags=creation,
        )
        # Wait briefly for local HTTP inbound to bind
        deadline = time.monotonic() + 2.5
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return -1
            try:
                with socket.create_connection(("127.0.0.1", http_p), timeout=0.2):
                    ready = True
                    break
            except OSError:
                time.sleep(0.08)
        if not ready:
            return -1
        return test_http_delay(http_p, test_url=test_url, timeout=timeout)
    except Exception:
        return -1
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if tmp_file:
            try:
                os.unlink(tmp_file)
            except OSError:
                pass


def run_updl_speedtest(
    http_port: int,
    size_kb: int = 1024,
    *,
    test_download: bool = True,
    test_upload: bool = True,
    timeout: float = 30.0,
) -> SpeedTestResult:
    """Measure download & upload throughput (Mbps) through the active local HTTP proxy."""
    res = SpeedTestResult()
    size_bytes = max(64, int(size_kb)) * 1024
    proxies = {
        "http": f"http://127.0.0.1:{http_port}",
        "https": f"http://127.0.0.1:{http_port}",
    }
    try:
        if test_download:
            t0 = time.perf_counter()
            r = requests.get(
                f"https://speed.cloudflare.com/__down?bytes={size_bytes}",
                proxies=proxies,
                timeout=timeout,
            )
            r.raise_for_status()
            elapsed = max(0.001, time.perf_counter() - t0)
            actual_bytes = len(r.content)
            res.download_elapsed_s = elapsed
            res.download_mbps = (actual_bytes * 8) / (elapsed * 1_000_000)

        if test_upload:
            payload = b"0" * size_bytes
            t0 = time.perf_counter()
            r2 = requests.post(
                "https://speed.cloudflare.com/__up",
                data=payload,
                proxies=proxies,
                timeout=timeout,
            )
            r2.raise_for_status()
            elapsed = max(0.001, time.perf_counter() - t0)
            res.upload_elapsed_s = elapsed
            res.upload_mbps = (size_bytes * 8) / (elapsed * 1_000_000)
    except Exception as exc:
        res.error = str(exc)
    return res
