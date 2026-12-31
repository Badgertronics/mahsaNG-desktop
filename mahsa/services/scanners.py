"""CDN Clean IP Scanner (Cloudflare/custom CIDR) & DNS Scanner with Iran DNS poisoning detection."""

from __future__ import annotations

import concurrent.futures
import ipaddress
import random
import socket
import ssl
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable

import requests

from mahsa.constants import CLOUDFLARE_CIDRS, DEFAULT_DNS_SCAN_LIST, POISONED_DNS_IPS


@dataclass
class IpScanResult:
    ip: str
    port: int
    latency_ms: int
    tls_ok: bool
    cert_cn: str = ""


@dataclass
class DnsScanResult:
    name: str
    ip: str
    doh_url: str
    udp_ms: int
    doh_ms: int
    poisoned: bool
    resolved_ip: str = ""


def sample_ips_from_cidrs(cidrs: list[str] | None = None, sample_size: int = 80) -> list[str]:
    """Expand or randomly sample IP addresses from a list of CIDR ranges or individual IPs."""
    ranges = cidrs or CLOUDFLARE_CIDRS
    candidates: list[str] = []
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []

    for entry in ranges:
        text = entry.strip()
        if not text:
            continue
        try:
            if "/" in text:
                networks.append(ipaddress.ip_network(text, strict=False))
            else:
                ipaddress.ip_address(text)
                candidates.append(text)
        except ValueError:
            continue

    if networks and len(candidates) < sample_size:
        needed = sample_size - len(candidates)
        per_net = max(1, needed // len(networks) + 1)
        for net in networks:
            total = net.num_addresses
            if total <= per_net:
                for addr in net.hosts():
                    candidates.append(str(addr))
            else:
                seen_offsets: set[int] = set()
                attempts = 0
                while len(seen_offsets) < per_net and attempts < per_net * 4:
                    attempts += 1
                    offset = random.randint(1, max(1, total - 2))
                    if offset not in seen_offsets:
                        seen_offsets.add(offset)
                        candidates.append(str(net.network_address + offset))

    random.shuffle(candidates)
    # Deduplicate preserving order
    unique = list(dict.fromkeys(candidates))
    return unique[:sample_size]


def test_cdn_ip(
    ip: str,
    port: int = 443,
    *,
    sni: str = "speed.cloudflare.com",
    check_tls: bool = True,
    timeout: float = 2.5,
) -> IpScanResult | None:
    start = time.perf_counter()
    try:
        raw_sock = socket.create_connection((ip, port), timeout=timeout)
        if check_tls:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with ctx.wrap_socket(raw_sock, server_hostname=sni or ip) as tls_sock:
                ms = max(1, int((time.perf_counter() - start) * 1000))
                cert = tls_sock.getpeercert() or {}
                cn = ""
                for item in cert.get("subject", ()):
                    for k, v in item:
                        if k == "commonName":
                            cn = v
                return IpScanResult(ip=ip, port=port, latency_ms=ms, tls_ok=True, cert_cn=cn)
        else:
            raw_sock.close()
            ms = max(1, int((time.perf_counter() - start) * 1000))
            return IpScanResult(ip=ip, port=port, latency_ms=ms, tls_ok=False)
    except Exception:
        return None


def scan_cdn_ips(
    cidrs: list[str] | None = None,
    *,
    port: int = 443,
    sni: str = "speed.cloudflare.com",
    sample_size: int = 60,
    max_latency_ms: int = 1500,
    check_tls: bool = True,
    threads: int = 20,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int, int, IpScanResult | None], None] | None = None,
) -> list[IpScanResult]:
    ips = sample_ips_from_cidrs(cidrs, sample_size=sample_size)
    total = len(ips)
    results: list[IpScanResult] = []
    completed = 0
    lock = threading.Lock()

    def _worker(ip: str) -> IpScanResult | None:
        if cancel_event and cancel_event.is_set():
            return None
        return test_cdn_ip(ip, port=port, sni=sni, check_tls=check_tls)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, threads)) as pool:
        futures = [pool.submit(_worker, ip) for ip in ips]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            with lock:
                completed += 1
                good = res if (res and res.latency_ms <= max_latency_ms) else None
                if good:
                    results.append(good)
                if progress_cb:
                    progress_cb(completed, total, good)

    results.sort(key=lambda r: r.latency_ms)
    return results


# ---- DNS Scanner with Poisoning Detection ----

def _build_dns_query_packet(domain: str, tx_id: int = 0x1234) -> bytes:
    header = struct.pack(">HHHHHH", tx_id, 0x0100, 1, 0, 0, 0)
    qname = b"".join(bytes([len(p)]) + p.encode("ascii") for p in domain.strip(".").split(".")) + b"\x00"
    question = qname + struct.pack(">HH", 1, 1)  # QTYPE=A, QCLASS=IN
    return header + question


def _parse_first_a_record(packet: bytes) -> str:
    if len(packet) < 12:
        return ""
    ancount = struct.unpack(">H", packet[6:8])[0]
    if ancount == 0:
        return ""
    idx = 12
    # Skip question QNAME
    while idx < len(packet) and packet[idx] != 0:
        if (packet[idx] & 0xC0) == 0xC0:
            idx += 2
            break
        idx += packet[idx] + 1
    else:
        idx += 1
    idx += 4  # QTYPE + QCLASS

    for _ in range(ancount):
        if idx + 12 > len(packet):
            break
        if (packet[idx] & 0xC0) == 0xC0:
            idx += 2
        else:
            while idx < len(packet) and packet[idx] != 0:
                idx += packet[idx] + 1
            idx += 1
        if idx + 10 > len(packet):
            break
        rtype, _rclass, _ttl, rdlen = struct.unpack(">HHIH", packet[idx : idx + 10])
        idx += 10
        if rtype == 1 and rdlen == 4 and idx + 4 <= len(packet):
            return socket.inet_ntoa(packet[idx : idx + 4])
        idx += rdlen
    return ""


def is_poisoned_dns_ip(ip: str) -> bool:
    return ip.strip() in POISONED_DNS_IPS


def query_udp_dns(server_ip: str, domain: str = "youtube.com", timeout: float = 2.5) -> tuple[int, str]:
    pkt = _build_dns_query_packet(domain, tx_id=random.randint(1, 65534))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    start = time.perf_counter()
    try:
        sock.sendto(pkt, (server_ip, 53))
        resp, _ = sock.recvfrom(1024)
        ms = max(1, int((time.perf_counter() - start) * 1000))
        ip = _parse_first_a_record(resp)
        return ms, ip
    except Exception:
        return -1, ""
    finally:
        sock.close()


def query_doh_dns(doh_url: str, domain: str = "youtube.com", timeout: float = 4.0) -> tuple[int, str]:
    if not doh_url:
        return -1, ""
    start = time.perf_counter()
    try:
        r = requests.get(
            doh_url,
            params={"name": domain, "type": "A"},
            headers={"Accept": "application/dns-json"},
            timeout=timeout,
        )
        if not r.ok:
            return -1, ""
        ms = max(1, int((time.perf_counter() - start) * 1000))
        data = r.json()
        for ans in data.get("Answer", []):
            if ans.get("type") == 1 and ans.get("data"):
                return ms, str(ans["data"])
        return ms, ""
    except Exception:
        return -1, ""


def scan_dns_servers(
    dns_list: list[tuple[str, str, str]] | None = None,
    *,
    test_domain: str = "youtube.com",
    cancel_event: threading.Event | None = None,
) -> list[DnsScanResult]:
    items = dns_list or DEFAULT_DNS_SCAN_LIST

    def _test(entry: tuple[str, str, str]) -> DnsScanResult:
        name, ip, doh_url = entry
        if cancel_event and cancel_event.is_set():
            return DnsScanResult(name, ip, doh_url, -1, -1, False, "")
        udp_ms, udp_resolved = query_udp_dns(ip, domain=test_domain)
        doh_ms, doh_resolved = query_doh_dns(doh_url, domain=test_domain) if doh_url else (-1, "")
        resolved = doh_resolved or udp_resolved
        poisoned = is_poisoned_dns_ip(udp_resolved) or is_poisoned_dns_ip(doh_resolved)
        return DnsScanResult(
            name=name,
            ip=ip,
            doh_url=doh_url,
            udp_ms=udp_ms,
            doh_ms=doh_ms,
            poisoned=poisoned,
            resolved_ip=resolved,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(_test, items))

    def _sort_key(r: DnsScanResult) -> tuple[int, int]:
        best = min([m for m in (r.doh_ms, r.udp_ms) if m > 0], default=999999)
        return (1 if r.poisoned else 0, best)

    results.sort(key=_sort_key)
    return results
