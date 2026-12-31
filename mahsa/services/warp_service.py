"""Cloudflare WARP free registration, WireGuard X25519 keygen, Noise & MASQUE config generators."""

from __future__ import annotations

import base64
import datetime
import secrets
from typing import Any

import requests

from mahsa.constants import ProtocolType
from mahsa.models import ServerProfile, WarpProfile

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, x25519

    HAS_X25519 = True
except ImportError:  # pragma: no cover
    HAS_X25519 = False


CLOUDFLARE_WARP_REG_URL = "https://api.cloudflareclient.com/v0a2158/reg"
CLOUDFLARE_WARP_DEFAULT_PUBKEY = "bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo="


def generate_wireguard_keypair() -> tuple[str, str]:
    """Generate a genuine Curve25519 (X25519) WireGuard (private_key_b64, public_key_b64)."""
    if not HAS_X25519:
        raise RuntimeError("cryptography package is required for X25519 WireGuard key generation.")
    priv = x25519.X25519PrivateKey.generate()
    pub = priv.public_key()
    priv_raw = priv.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_raw = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(priv_raw).decode("ascii"), base64.b64encode(pub_raw).decode("ascii")


def decode_warp_reserved(client_id_b64: str) -> str:
    """Decode Cloudflare WARP base64 client_id into 3-byte reserved string 'b0,b1,b2'."""
    if not client_id_b64:
        return "0,0,0"
    pad = (-len(client_id_b64)) % 4
    raw = base64.b64decode(client_id_b64 + "=" * pad)
    if len(raw) < 3:
        return "0,0,0"
    return f"{raw[0]},{raw[1]},{raw[2]}"


def register_cloudflare_warp(
    *,
    clean_ip: str = "162.159.192.1",
    clean_port: int = 2408,
    remarks: str = "Mahsa WARP",
    http_proxy_port: int | None = None,
    timeout: float = 15.0,
) -> WarpProfile:
    """Register a free Cloudflare WARP WireGuard account and return a populated WarpProfile."""
    priv_b64, pub_b64 = generate_wireguard_keypair()
    install_id = secrets.token_urlsafe(16)
    tos = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    payload = {
        "key": pub_b64,
        "install_id": install_id,
        "fcm_token": f"{install_id}:APA91b{secrets.token_urlsafe(32)}",
        "tos": tos,
        "model": "PC",
        "serial_number": install_id[:12],
        "locale": "en_US",
    }
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "User-Agent": "okhttp/3.12.1",
        "CF-Client-Version": "a-6.11-2223",
    }
    proxies = (
        {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
        if http_proxy_port
        else None
    )
    resp = requests.post(CLOUDFLARE_WARP_REG_URL, json=payload, headers=headers, proxies=proxies, timeout=timeout)
    resp.raise_for_status()
    data: dict[str, Any] = resp.json()

    cfg = data.get("config", {})
    iface = cfg.get("interface", {}).get("addresses", {})
    v4 = iface.get("v4", "172.16.0.2")
    v6 = iface.get("v6", "")
    local_addr = f"{v4}/32,{v6}/128" if v6 else f"{v4}/32"

    peers = cfg.get("peers", [])
    peer_pub = peers[0].get("public_key", CLOUDFLARE_WARP_DEFAULT_PUBKEY) if peers else CLOUDFLARE_WARP_DEFAULT_PUBKEY
    client_id = cfg.get("client_id", "")
    reserved = decode_warp_reserved(client_id)

    return WarpProfile(
        remarks=remarks,
        ip=clean_ip or "162.159.192.1",
        port=int(clean_port or 2408),
        public_key=peer_pub,
        private_key=priv_b64,
        local_address=local_addr,
        reserved=reserved,
        mtu=1280,
        keepalive=0,
        wnoise="quic",
        wnoisecount="15",
        wnoisedelay="1-2",
        wpayloadsize="5-10",
    )


def warp_to_server_profile(warp: WarpProfile) -> ServerProfile:
    return ServerProfile(
        protocol=ProtocolType.WIREGUARD.value,
        remarks=warp.remarks or "Mahsa WARP",
        address=warp.ip,
        port=int(warp.port),
        user_id=warp.private_key,
        public_key=warp.public_key,
        preshared_key=warp.preshared_key,
        local_address=warp.local_address,
        reserved=warp.reserved,
        mtu=int(warp.mtu or 1280),
        keepalive=int(warp.keepalive or 0),
        wnoise=warp.wnoise,
        wnoisecount=warp.wnoisecount,
        wnoisedelay=warp.wnoisedelay,
        wpayloadsize=warp.wpayloadsize,
    )


def generate_masque_p256_keypair() -> tuple[str, str]:
    """Generate an ECDSA P-256 PKCS#8 PEM private key and SPKI base64 public key for Mahsa Xray-core MASQUE."""
    if not HAS_X25519:
        raise RuntimeError("cryptography package is required for ECDSA P-256 MASQUE key generation.")
    priv = ec.generate_private_key(ec.SECP256R1())
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    pub_der = priv.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return priv_pem, base64.b64encode(pub_der).decode("ascii")


def register_cloudflare_masque(
    *,
    remarks: str = "Mahsa MASQUE",
    endpoint: str = "162.159.198.1",
    port: int = 443,
    transport: str = "h3",
    http_proxy_port: int | None = None,
    timeout: float = 15.0,
) -> ServerProfile:
    """Register a Cloudflare MASQUE P-256 identity (or fall back to local P-256 PEM if offline)."""
    priv_pem, pub_spki_b64 = generate_masque_p256_keypair()
    local_addr = "172.16.0.2/32"
    try:
        install_id = secrets.token_urlsafe(16)
        tos = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        payload = {
            "key": pub_spki_b64,
            "install_id": install_id,
            "fcm_token": f"{install_id}:APA91b{secrets.token_urlsafe(32)}",
            "tos": tos,
            "model": "PC",
            "serial_number": install_id[:12],
            "locale": "en_US",
        }
        headers = {
            "Content-Type": "application/json; charset=UTF-8",
            "User-Agent": "okhttp/3.12.1",
            "CF-Client-Version": "a-6.11-2223",
        }
        proxies = (
            {"http": f"http://127.0.0.1:{http_proxy_port}", "https": f"http://127.0.0.1:{http_proxy_port}"}
            if http_proxy_port
            else None
        )
        r = requests.post(CLOUDFLARE_WARP_REG_URL, json=payload, headers=headers, proxies=proxies, timeout=timeout)
        if r.ok:
            data = r.json()
            iface = data.get("config", {}).get("interface", {}).get("addresses", {})
            v4 = iface.get("v4", "172.16.0.2")
            v6 = iface.get("v6", "")
            local_addr = f"{v4}/32,{v6}/128" if v6 else f"{v4}/32"
    except Exception:
        pass

    return build_masque_profile(
        remarks=remarks,
        endpoint=endpoint,
        port=port,
        transport=transport,
        private_key_pem=priv_pem,
        local_address=local_addr,
    )


def build_masque_profile(
    *,
    remarks: str = "Mahsa MASQUE",
    endpoint: str = "162.159.198.1",
    port: int = 443,
    transport: str = "h3",
    sni: str = "consumer-masque.cloudflareclient.com",
    dns: str = "1.1.1.1",
    mtu: int = 1280,
    keepalive: int = 30,
    allow_insecure: bool = False,
    pin_sha256: str = "",
    ech_doh: str = "",
    wnoise: str = "quic",
    wnoisecount: str = "10",
    wpayloadsize: str = "5-10",
    private_key_pem: str = "",
    local_address: str = "172.16.0.2/32",
) -> ServerProfile:
    norm_transport = "h2" if str(transport).lower() in ("h2", "http2") else "h3"
    key_pem = private_key_pem.strip()
    if not key_pem and HAS_X25519:
        key_pem, _ = generate_masque_p256_keypair()
    return ServerProfile(
        protocol=ProtocolType.MASQUE.value,
        remarks=remarks,
        address=endpoint,
        port=int(port),
        user_id=key_pem,
        local_address=local_address,
        sni=sni,
        allow_insecure=allow_insecure,
        mtu=mtu,
        keepalive=keepalive,
        wnoise=wnoise,
        wnoisecount=wnoisecount,
        wpayloadsize=wpayloadsize,
        extra={
            "transport": norm_transport,
            "dns": dns,
            "pin_sha256": pin_sha256,
            "ech_doh": ech_doh,
        },
    )
