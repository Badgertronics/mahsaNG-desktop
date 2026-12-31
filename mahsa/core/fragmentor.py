"""Native asyncio port of MahsaNG's TLS_Fragmentor, HTTPS_Fragmentor, DoH_over_Fragment, and BackServ."""

from __future__ import annotations

import asyncio
import json
import random
import socket
import ssl
import urllib.parse
from typing import Any


def pick_k_random_splits(k: int, length: int) -> list[int]:
    """Pick k sorted random split indices inside (1..length-1), matching MahsaNG's pickKRandomInts."""
    if length <= 1 or k <= 0:
        return []
    k = min(k, length - 1)
    indices = random.sample(range(1, length), k)
    indices.sort()
    return indices


async def send_fragmented(
    writer: asyncio.StreamWriter,
    data: bytes,
    num_fragments: int,
    fragment_sleep: float,
) -> None:
    if not data:
        return
    if num_fragments <= 1 or len(data) <= 1:
        writer.write(data)
        await writer.drain()
        return

    splits = pick_k_random_splits(num_fragments - 1, len(data))
    prev = 0
    for nxt in splits:
        writer.write(data[prev:nxt])
        await writer.drain()
        if fragment_sleep > 0:
            await asyncio.sleep(fragment_sleep)
        prev = nxt
    writer.write(data[prev:])
    await writer.drain()


def _enable_nodelay(writer: asyncio.StreamWriter) -> None:
    sock = writer.get_extra_info("socket")
    if sock is not None:
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            chunk = await reader.read(8192)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
    except (OSError, asyncio.CancelledError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


class TLSFragmentorServer:
    """Local TCP proxy that fragments the first upstream TLS ClientHello packet."""

    def __init__(
        self,
        listen_host: str,
        listen_port: int,
        target_host: str,
        target_port: int,
        *,
        is_fragment: bool = True,
        num_fragment: int = 77,
        fragment_sleep: float = 0.005,
        first_time_sleep: float = 0.02,
    ) -> None:
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.target_host = target_host
        self.target_port = target_port
        self.is_fragment = is_fragment
        self.num_fragment = num_fragment
        self.fragment_sleep = fragment_sleep
        self.first_time_sleep = first_time_sleep
        self._server: asyncio.AbstractServer | None = None
        self.bound_port: int = listen_port

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._handle_client, self.listen_host, self.listen_port)
        sockets = self._server.sockets or []
        if sockets:
            self.bound_port = sockets[0].getsockname()[1]
        return self.bound_port

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        backend_writer: asyncio.StreamWriter | None = None
        try:
            backend_reader, backend_writer = await asyncio.wait_for(
                asyncio.open_connection(self.target_host, self.target_port), timeout=10.0
            )
            _enable_nodelay(backend_writer)
            down_task = asyncio.create_task(_pipe(backend_reader, writer))

            if self.first_time_sleep > 0:
                await asyncio.sleep(self.first_time_sleep)
            first_packet = await reader.read(8192)
            if first_packet:
                if self.is_fragment:
                    await send_fragmented(backend_writer, first_packet, self.num_fragment, self.fragment_sleep)
                else:
                    backend_writer.write(first_packet)
                    await backend_writer.drain()
                await _pipe(reader, backend_writer)
            await down_task
        except Exception:
            pass
        finally:
            for w in (writer, backend_writer):
                if w is not None:
                    try:
                        w.close()
                    except Exception:
                        pass


class HTTPSFragmentorProxy:
    """Local HTTP CONNECT proxy with optional DoH resolution and TLS ClientHello fragmentation."""

    def __init__(
        self,
        listen_host: str = "127.0.0.1",
        listen_port: int = 4500,
        *,
        override_target_ip: str = "",
        override_target_port: int = -1,
        doh_resolver: "DoHOverFragment | None" = None,
        is_fragment: bool = True,
        num_fragment: int = 77,
        fragment_sleep: float = 0.005,
    ) -> None:
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.override_target_ip = override_target_ip
        self.override_target_port = override_target_port
        self.doh_resolver = doh_resolver
        self.is_fragment = is_fragment
        self.num_fragment = num_fragment
        self.fragment_sleep = fragment_sleep
        self._server: asyncio.AbstractServer | None = None
        self.bound_port: int = listen_port

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._handle_client, self.listen_host, self.listen_port)
        sockets = self._server.sockets or []
        if sockets:
            self.bound_port = sockets[0].getsockname()[1]
        return self.bound_port

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        backend_writer: asyncio.StreamWriter | None = None
        try:
            header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
            first_line = header.split(b"\r\n", 1)[0].decode("latin-1")
            parts = first_line.split()
            if len(parts) < 2 or parts[0].upper() != "CONNECT":
                writer.write(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n")
                await writer.drain()
                return

            host_port = parts[1]
            if ":" in host_port:
                req_host, req_port_s = host_port.rsplit(":", 1)
                req_port = int(req_port_s)
            else:
                req_host, req_port = host_port, 443

            target_host = self.override_target_ip or req_host
            target_port = self.override_target_port if self.override_target_port > 0 else req_port

            if not self.override_target_ip and self.doh_resolver is not None:
                resolved = await self.doh_resolver.query(req_host)
                if resolved:
                    target_host = resolved

            backend_reader, backend_writer = await asyncio.wait_for(
                asyncio.open_connection(target_host, target_port), timeout=10.0
            )
            _enable_nodelay(backend_writer)
            writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await writer.drain()

            down_task = asyncio.create_task(_pipe(backend_reader, writer))
            first_packet = await reader.read(8192)
            if first_packet:
                if self.is_fragment:
                    await send_fragmented(backend_writer, first_packet, self.num_fragment, self.fragment_sleep)
                else:
                    backend_writer.write(first_packet)
                    await backend_writer.drain()
                await _pipe(reader, backend_writer)
            await down_task
        except Exception:
            try:
                writer.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                await writer.drain()
            except Exception:
                pass
        finally:
            for w in (writer, backend_writer):
                if w is not None:
                    try:
                        w.close()
                    except Exception:
                        pass


class DoHOverFragment:
    """DNS-over-HTTPS (JSON format) with offline DNS cache and fragmented TLS transport."""

    def __init__(
        self,
        doh_url: str = "cloudflare",
        target_ip: str = "162.159.135.42",
        target_port: int = 443,
        *,
        is_fragment: bool = True,
        num_fragment: int = 77,
        fragment_sleep: float = 0.005,
        offline_dns: dict[str, str] | None = None,
    ) -> None:
        if doh_url == "google":
            self.doh_url = "https://dns.google/resolve?name="
        elif doh_url in ("cloudflare", ""):
            self.doh_url = "https://cloudflare-dns.com/dns-query?name="
        else:
            self.doh_url = doh_url
        self.target_ip = target_ip
        self.target_port = target_port
        self.is_fragment = is_fragment
        self.num_fragment = num_fragment
        self.fragment_sleep = fragment_sleep
        self.dns_cache: dict[str, str] = dict(offline_dns or {})

    async def query(self, domain: str) -> str | None:
        if domain in self.dns_cache:
            return self.dns_cache[domain]
        parsed = urllib.parse.urlparse(self.doh_url)
        host = parsed.hostname or "cloudflare-dns.com"
        path = parsed.path or "/dns-query"
        query_str = f"name={urllib.parse.quote(domain)}&type=A"

        try:
            ctx = ssl.create_default_context()
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.target_ip or host, self.target_port, ssl=ctx, server_hostname=host),
                timeout=8.0,
            )
            req = (
                f"GET {path}?{query_str} HTTP/1.1\r\n"
                f"Host: {host}\r\n"
                f"Accept: application/dns-json\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii")
            writer.write(req)
            await writer.drain()
            raw = await asyncio.wait_for(reader.read(65536), timeout=8.0)
            writer.close()
            _, _, body = raw.partition(b"\r\n\r\n")
            data: dict[str, Any] = json.loads(body.decode("utf-8", errors="replace"))
            for ans in data.get("Answer", []):
                if ans.get("type") == 1 and ans.get("data"):
                    ip = str(ans["data"])
                    self.dns_cache[domain] = ip
                    return ip
        except Exception:
            return None
        return None


class BackServManager:
    """Unified lifecycle manager for MahsaNG local TLS (:2500) and HTTPS (:4500) fragmentor services."""

    def __init__(self) -> None:
        self.tls_server: TLSFragmentorServer | None = None
        self.https_server: HTTPSFragmentorProxy | None = None
        self.doh: DoHOverFragment | None = None

    async def start_tls(
        self,
        target_ip: str,
        target_port: int,
        *,
        listen_port: int = 2500,
        num_fragment: int = 77,
        fragment_sleep: float = 0.005,
    ) -> int:
        await self.stop_tls()
        self.tls_server = TLSFragmentorServer(
            "127.0.0.1",
            listen_port,
            target_ip,
            target_port,
            is_fragment=True,
            num_fragment=num_fragment,
            fragment_sleep=fragment_sleep,
        )
        return await self.tls_server.start()

    async def stop_tls(self) -> None:
        if self.tls_server:
            await self.tls_server.stop()
            self.tls_server = None

    async def start_https(
        self,
        *,
        listen_port: int = 4500,
        doh_url: str = "cloudflare",
        doh_ip: str = "162.159.135.42",
        num_fragment: int = 77,
        fragment_sleep: float = 0.005,
        offline_dns: dict[str, str] | None = None,
    ) -> int:
        await self.stop_https()
        self.doh = DoHOverFragment(
            doh_url=doh_url,
            target_ip=doh_ip,
            target_port=443,
            is_fragment=True,
            num_fragment=num_fragment,
            fragment_sleep=fragment_sleep,
            offline_dns=offline_dns,
        )
        self.https_server = HTTPSFragmentorProxy(
            "127.0.0.1",
            listen_port,
            doh_resolver=self.doh,
            is_fragment=True,
            num_fragment=num_fragment,
            fragment_sleep=fragment_sleep,
        )
        return await self.https_server.start()

    async def stop_https(self) -> None:
        if self.https_server:
            await self.https_server.stop()
            self.https_server = None
        self.doh = None

    async def stop_all(self) -> None:
        await self.stop_tls()
        await self.stop_https()
