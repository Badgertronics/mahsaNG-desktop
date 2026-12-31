"""Live localhost integration tests for native TLS_Fragmentor & HTTPS_Fragmentor."""

import asyncio

from mahsa.core.fragmentor import (
    HTTPSFragmentorProxy,
    TLSFragmentorServer,
    pick_k_random_splits,
)


def test_pick_k_random_splits():
    splits = pick_k_random_splits(5, 100)
    assert len(splits) == 5
    assert splits == sorted(splits)
    assert all(1 <= x < 100 for x in splits)


def test_tls_fragmentor_live_localhost():
    async def _run():
        received_chunks: list[bytes] = []

        async def echo_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            total = b""
            while len(total) < 60:
                chunk = await asyncio.wait_for(reader.read(4096), timeout=3.0)
                if not chunk:
                    break
                received_chunks.append(chunk)
                total += chunk
            writer.write(b"ACK:" + total)
            await writer.drain()
            writer.close()

        backend = await asyncio.start_server(echo_handler, "127.0.0.1", 0)
        backend_port = backend.sockets[0].getsockname()[1]

        frag = TLSFragmentorServer(
            "127.0.0.1",
            0,
            "127.0.0.1",
            backend_port,
            is_fragment=True,
            num_fragment=6,
            fragment_sleep=0.005,
            first_time_sleep=0.005,
        )
        frag_port = await frag.start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", frag_port)
            payload = b"CLIENT_HELLO_" + b"X" * 47  # 60 bytes
            writer.write(payload)
            await writer.drain()
            resp = await asyncio.wait_for(reader.read(4096), timeout=5.0)
            writer.close()
            assert resp == b"ACK:" + payload
            assert len(received_chunks) >= 2  # Proves payload arrived fragmented!
        finally:
            await frag.stop()
            backend.close()
            await backend.wait_closed()

    asyncio.run(_run())


def test_https_fragmentor_connect_tunnel():
    async def _run():
        async def backend_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            data = await asyncio.wait_for(reader.readexactly(len(b"HELLO_FRAGMENTED_TLS")), timeout=3.0)
            writer.write(b"OK:" + data)
            await writer.drain()
            writer.close()

        backend = await asyncio.start_server(backend_handler, "127.0.0.1", 0)
        bport = backend.sockets[0].getsockname()[1]

        proxy = HTTPSFragmentorProxy(
            "127.0.0.1",
            0,
            is_fragment=True,
            num_fragment=4,
            fragment_sleep=0.002,
        )
        pport = await proxy.start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", pport)
            writer.write(f"CONNECT 127.0.0.1:{bport} HTTP/1.1\r\nHost: 127.0.0.1:{bport}\r\n\r\n".encode())
            await writer.drain()
            resp_hdr = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=3.0)
            assert b"200 Connection Established" in resp_hdr
            writer.write(b"HELLO_FRAGMENTED_TLS")
            await writer.drain()
            body = await asyncio.wait_for(reader.read(1024), timeout=3.0)
            writer.close()
            assert body == b"OK:HELLO_FRAGMENTED_TLS"
        finally:
            await proxy.stop()
            backend.close()
            await backend.wait_closed()

    asyncio.run(_run())
