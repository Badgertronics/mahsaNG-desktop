"""Parallel TCP ping, Multi-Outbound Batched Xray Real Delay ping (generate_204), and Up/Down Speed Test."""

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

from mahsa.constants import ProtocolType
from mahsa.core.config_builder import build_proxy_outbound, build_xray_config
from mahsa.models import FragmentSettings, ServerProfile
from mahsa.storage import StorageManager

_PORT_LOCK = threading.Lock()


@dataclass
class SpeedTestResult:
    download_mbps: float = 0.0
    upload_mbps: float = 0.0
    download_elapsed_s: float = 0.0
    upload_elapsed_s: float = 0.0
    error: str = ""


def tcping_once(host: str, port: int, timeout: float = 2.0) -> int:
    if not host or not port:
        return -1
    start = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return max(1, int((time.perf_counter() - start) * 1000))
    except Exception:
        return -1


def tcping(host: str, port: int, attempts: int = 2, timeout: float = 2.0) -> int:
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
    result_cb: Callable[[ServerProfile, int, int, int], None] | None = None,
    max_workers: int = 64,
) -> dict[str, int]:
    """High-concurrency streaming TCP ping across arbitrarily large server lists."""
    results: dict[str, int] = {}
    total = len(servers)
    if total == 0:
        return results

    attempts = 1 if total > 200 else 2
    timeout = 1.8 if total > 200 else 2.5
    done_count = 0
    done_lock = threading.Lock()

    def _run(srv: ServerProfile) -> tuple[ServerProfile, int] | None:
        nonlocal done_count
        if cancel_event and cancel_event.is_set():
            return None
        ms = tcping(srv.address, srv.port, attempts=attempts, timeout=timeout)
        srv.latency_ms = ms
        with done_lock:
            done_count += 1
            cur = done_count
        if progress_cb:
            progress_cb(srv, ms)
        if result_cb:
            result_cb(srv, ms, cur, total)
        return srv, ms

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, max(1, total))) as pool:
        futures = [pool.submit(_run, srv) for srv in servers]
        for fut in concurrent.futures.as_completed(futures):
            if cancel_event and cancel_event.is_set():
                for pending in futures:
                    pending.cancel()
                break
            item = fut.result()
            if item is not None:
                srv, ms = item
                results[srv.id] = ms
    return results


def test_http_delay(
    http_port: int,
    test_url: str = "https://www.google.com/generate_204",
    timeout: float = 5.0,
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


def _pick_free_ports(count: int) -> list[int]:
    """Allocate `count` distinct free localhost TCP ports atomically."""
    sockets: list[socket.socket] = []
    ports: list[int] = []
    with _PORT_LOCK:
        try:
            for _ in range(count):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.bind(("127.0.0.1", 0))
                ports.append(s.getsockname()[1])
                sockets.append(s)
        finally:
            for s in sockets:
                s.close()
    return ports


def _kill_proc(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=0.6)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=0.8)
        except Exception:
            pass


def real_ping_profile(
    storage: StorageManager,
    xray_binary: Path,
    profile: ServerProfile,
    *,
    test_url: str = "https://www.google.com/generate_204",
    timeout: float = 5.0,
) -> int:
    """Measure real outbound HTTP delay through an isolated ephemeral Xray-core process."""
    if not profile.protocol_enum.is_xray_native:
        return tcping(profile.address, profile.port)

    socks_p, http_p = _pick_free_ports(2)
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
        deadline = time.monotonic() + 2.0
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return -1
            try:
                with socket.create_connection(("127.0.0.1", http_p), timeout=0.15):
                    ready = True
                    break
            except OSError:
                time.sleep(0.05)
        if not ready:
            return -1
        return test_http_delay(http_p, test_url=test_url, timeout=timeout)
    except Exception:
        return -1
    finally:
        _kill_proc(proc)
        if tmp_file:
            try:
                os.unlink(tmp_file)
            except OSError:
                pass


def _build_batch_xray_config(
    storage: StorageManager,
    batch: list[ServerProfile],
    ports: list[int],
) -> tuple[dict, list[tuple[ServerProfile, int]]]:
    """Build a single Xray JSON config mapping N local HTTP inbounds 1-to-1 to N server outbounds."""
    inbounds: list[dict] = []
    outbounds: list[dict] = []
    rules: list[dict] = []
    valid_pairs: list[tuple[ServerProfile, int]] = []
    base_frag = storage.settings.fragment

    for idx, (srv, port) in enumerate(zip(batch, ports)):
        if not srv.protocol_enum.is_xray_native or srv.protocol_enum in (ProtocolType.CUSTOM, ProtocolType.CHAIN):
            continue
        try:
            frag_dict = base_frag.to_dict()
            if srv.fragment_override:
                frag_dict.update({k: v for k, v in srv.fragment_override.items() if k in frag_dict})
            frag = FragmentSettings.from_dict(frag_dict)
            ob = build_proxy_outbound(srv, storage.settings, frag, tag=f"out-{idx}")
        except Exception:
            continue

        in_tag = f"in-{idx}"
        inbounds.append(
            {
                "tag": in_tag,
                "listen": "127.0.0.1",
                "port": port,
                "protocol": "http",
                "settings": {"userLevel": 8},
            }
        )
        outbounds.append(ob)
        rules.append({"type": "field", "inboundTag": [in_tag], "outboundTag": f"out-{idx}"})
        valid_pairs.append((srv, port))

    cfg = {
        "log": {"loglevel": "none"},
        "inbounds": inbounds,
        "outbounds": outbounds + [{"tag": "direct", "protocol": "freedom", "settings": {}}],
        "routing": {"domainStrategy": "AsIs", "rules": rules},
    }
    return cfg, valid_pairs


def batch_real_ping(
    storage: StorageManager,
    xray_binary: Path,
    servers: list[ServerProfile],
    *,
    test_url: str = "https://www.google.com/generate_204",
    timeout: float = 5.0,
    batch_size: int = 32,
    max_http_workers: int = 32,
    cancel_event: threading.Event | None = None,
    result_cb: Callable[[ServerProfile, int, int, int], None] | None = None,
) -> dict[str, int]:
    """
    Parallel multi-outbound batched Xray Real Delay ping.
    Streams every single server's ping immediately via `result_cb(srv, ms, done, total)`
    so UI updates live without freezing even on 12,000+ configs.
    """
    results: dict[str, int] = {}
    total = len(servers)
    if total == 0:
        return results

    done_count = 0
    done_lock = threading.Lock()

    def _record(srv: ServerProfile, ms: int) -> None:
        nonlocal done_count
        srv.latency_ms = ms
        results[srv.id] = ms
        with done_lock:
            done_count += 1
            cur = done_count
        if result_cb:
            result_cb(srv, ms, cur, total)

    # Separate simple Xray-native profiles (batchable) from custom/chain/sidecar
    batchable: list[ServerProfile] = []
    standalone: list[ServerProfile] = []
    for s in servers:
        if s.protocol_enum.is_xray_native and s.protocol_enum not in (ProtocolType.CUSTOM, ProtocolType.CHAIN):
            batchable.append(s)
        else:
            standalone.append(s)

    # Process batchable servers in chunks of `batch_size` using 1 Xray process per chunk
    for start in range(0, len(batchable), max(1, batch_size)):
        if cancel_event and cancel_event.is_set():
            break
        chunk = batchable[start : start + batch_size]
        ports = _pick_free_ports(len(chunk))
        cfg, pairs = _build_batch_xray_config(storage, chunk, ports)

        skipped_ids = {s.id for s in chunk} - {s.id for s, _ in pairs}
        for s in chunk:
            if s.id in skipped_ids:
                _record(s, -1)

        if not pairs:
            continue

        tmp_file = None
        proc = None
        batch_ok = False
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
            first_port = pairs[0][1]
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                if cancel_event and cancel_event.is_set():
                    break
                if proc.poll() is not None:
                    break
                try:
                    with socket.create_connection(("127.0.0.1", first_port), timeout=0.15):
                        batch_ok = True
                        break
                except OSError:
                    time.sleep(0.05)

            if batch_ok and not (cancel_event and cancel_event.is_set()):
                def _probe(pair: tuple[ServerProfile, int]) -> None:
                    srv, p = pair
                    if cancel_event and cancel_event.is_set():
                        return
                    ms = test_http_delay(p, test_url=test_url, timeout=timeout)
                    _record(srv, ms)

                with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_http_workers, len(pairs))) as pool:
                    futs = [pool.submit(_probe, pair) for pair in pairs]
                    for fut in concurrent.futures.as_completed(futs):
                        if cancel_event and cancel_event.is_set():
                            for f in futs:
                                f.cancel()
                            break
                        try:
                            fut.result()
                        except Exception:
                            pass
        finally:
            _kill_proc(proc)
            if tmp_file:
                try:
                    os.unlink(tmp_file)
                except OSError:
                    pass

        # Fallback: if a malformed config caused the whole batch Xray process to reject startup,
        # test each server in this chunk in parallel individually so valid configs still get results!
        if not batch_ok and not (cancel_event and cancel_event.is_set()):
            def _fallback_one(srv: ServerProfile) -> None:
                if cancel_event and cancel_event.is_set():
                    return
                ms = real_ping_profile(storage, xray_binary, srv, test_url=test_url, timeout=timeout)
                _record(srv, ms)

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(pairs))) as pool:
                futs = [pool.submit(_fallback_one, srv) for srv, _ in pairs]
                for fut in concurrent.futures.as_completed(futs):
                    if cancel_event and cancel_event.is_set():
                        break
                    try:
                        fut.result()
                    except Exception:
                        pass

    # Standalone (custom / chain / sidecar) in parallel
    if standalone and not (cancel_event and cancel_event.is_set()):
        def _test_standalone(srv: ServerProfile) -> None:
            if cancel_event and cancel_event.is_set():
                return
            ms = real_ping_profile(storage, xray_binary, srv, test_url=test_url, timeout=timeout)
            _record(srv, ms)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(standalone))) as pool:
            futs = [pool.submit(_test_standalone, srv) for srv in standalone]
            for fut in concurrent.futures.as_completed(futs):
                if cancel_event and cancel_event.is_set():
                    break
                try:
                    fut.result()
                except Exception:
                    pass

    return results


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
