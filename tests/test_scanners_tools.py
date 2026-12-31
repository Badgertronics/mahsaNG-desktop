"""Tests for Scanners, DNS poisoning detection, WARP keygen, YouTube ServerLess, Rotating Engine & QR."""

import base64
import json

from mahsa.models import ServerProfile
from mahsa.services.free_configs import RotatingConfigEngine
from mahsa.services.qr_utils import generate_qr_png_bytes
from mahsa.services.scanners import is_poisoned_dns_ip, sample_ips_from_cidrs
from mahsa.services.warp_service import (
    build_masque_profile,
    decode_warp_reserved,
    generate_wireguard_keypair,
)
from mahsa.services.youtube_service import build_youtube_serverless_profile
from mahsa.storage import StorageManager


def test_warp_keygen_and_reserved_and_masque():
    priv, pub = generate_wireguard_keypair()
    assert len(base64.b64decode(priv)) == 32
    assert len(base64.b64decode(pub)) == 32

    cid = base64.b64encode(bytes([14, 99, 201, 1, 2])).decode()
    assert decode_warp_reserved(cid) == "14,99,201"

    masque = build_masque_profile(endpoint="162.159.198.1", port=443)
    assert masque.protocol == "masque"
    assert masque.extra["transport"] == "h3"
    assert "BEGIN PRIVATE KEY" in masque.user_id


def test_youtube_serverless_generator():
    prof = build_youtube_serverless_profile(isp="irancell", mode="xray_serverless")
    assert prof.protocol == "custom"
    doc = json.loads(prof.raw_json)
    assert doc["outbounds"][0]["settings"]["fragment"]["packets"] == "tlshello"
    assert "domain:youtube.com" in doc["dns"]["hosts"]


def test_scanners_and_dns_poisoning():
    assert is_poisoned_dns_ip("10.10.34.35") is True
    assert is_poisoned_dns_ip("142.250.190.78") is False

    ips = sample_ips_from_cidrs(["104.16.0.0/24"], sample_size=15)
    assert len(ips) == 15
    assert all(ip.startswith("104.16.0.") for ip in ips)


def test_rotating_config_engine(tmp_path):
    st = StorageManager(tmp_path / "rot")
    s1 = st.add_server(ServerProfile(remarks="S1", address="1.1.1.1", port=443, latency_ms=100), select=True)
    s2 = st.add_server(ServerProfile(remarks="S2", address="2.2.2.2", port=443, latency_ms=200))

    switched: list[str] = []
    engine = RotatingConfigEngine(st, lambda: 100, lambda srv: switched.append(srv.id))
    nxt = engine.rotate_now("test")
    assert nxt is not None and nxt.id == s2.id
    assert switched == [s2.id]
    assert engine.pick_next_server(s2.id).id == s1.id


def test_qr_generation():
    png = generate_qr_png_bytes("vless://id@example.com:443#Test")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
