"""YouTube Direct / ServerLess TLS Fragment & HTTPS Fragmentor config generator."""

from __future__ import annotations

import json

from mahsa.constants import ISP_PRESETS, ProtocolType
from mahsa.models import ServerProfile


def build_youtube_serverless_profile(
    *,
    remarks: str = "YouTube Direct (ServerLess TLS Frag)",
    isp: str = "mci",
    clean_ip: str = "",
    doh_url: str = "",
    packets: str = "",
    length: str = "",
    interval: str = "",
    socks_port: int = 10808,
    http_port: int = 10809,
    mode: str = "xray_serverless",  # "xray_serverless" | "https_fragmentor"
) -> ServerProfile:
    preset = ISP_PRESETS.get(isp, ISP_PRESETS["other"])
    eff_ip = clean_ip.strip() or str(preset["clean_ip"])
    eff_doh = doh_url.strip() or str(preset["doh"])
    eff_packets = packets.strip() or str(preset["packets"])
    eff_length = length.strip() or str(preset["length"])
    eff_interval = interval.strip() or str(preset["interval"])

    if mode == "https_fragmentor":
        cfg = {
            "remarks": remarks,
            "log": {"loglevel": "warning"},
            "dns": {"hosts": {}, "servers": [eff_doh]},
            "inbounds": [
                {
                    "tag": "socks",
                    "port": socks_port,
                    "listen": "127.0.0.1",
                    "protocol": "socks",
                    "sniffing": {"enabled": True, "destOverride": ["http", "tls"]},
                    "settings": {"auth": "noauth", "udp": True},
                },
                {
                    "tag": "http",
                    "port": http_port,
                    "listen": "127.0.0.1",
                    "protocol": "http",
                    "sniffing": {"enabled": True, "destOverride": ["http", "tls"]},
                    "settings": {"userLevel": 8},
                },
            ],
            "outbounds": [
                {
                    "tag": "pyprox",
                    "protocol": "http",
                    "settings": {"servers": [{"address": "127.0.0.1", "port": 4500}]},
                },
                {"tag": "direct", "protocol": "freedom", "settings": {}},
                {"tag": "block", "protocol": "blackhole", "settings": {"response": {"type": "http"}}},
            ],
            "routing": {
                "domainStrategy": "IPIfNonMatch",
                "rules": [
                    {"type": "field", "domain": ["cloudflare-dns.com", "dns.google"], "outboundTag": "pyprox"},
                    {"type": "field", "ip": ["geoip:ir", "geoip:private"], "outboundTag": "direct"},
                    {"type": "field", "domain": ["geosite:category-ir", "geosite:private"], "outboundTag": "direct"},
                    {"type": "field", "ip": ["10.10.34.34", "10.10.34.35", "10.10.34.36"], "outboundTag": "block"},
                ],
            },
        }
    else:
        cfg = {
            "remarks": remarks,
            "log": {"loglevel": "warning", "dnsLog": False},
            "dns": {
                "tag": "dns",
                "hosts": {
                    "cloudflare-dns.com": [eff_ip, "172.67.73.38", "104.19.155.92", "104.16.124.175"],
                    "domain:youtube.com": ["google.com"],
                },
                "servers": [eff_doh],
            },
            "inbounds": [
                {
                    "protocol": "socks",
                    "tag": "socks-in",
                    "listen": "127.0.0.1",
                    "port": socks_port,
                    "settings": {"auth": "noauth", "udp": True, "userLevel": 8},
                    "sniffing": {"enabled": True, "destOverride": ["http", "tls"]},
                },
                {
                    "protocol": "http",
                    "tag": "http-in",
                    "listen": "127.0.0.1",
                    "port": http_port,
                    "settings": {"userLevel": 8},
                    "sniffing": {"enabled": True, "destOverride": ["http", "tls"]},
                },
            ],
            "outbounds": [
                {
                    "protocol": "freedom",
                    "tag": "fragment-out",
                    "domainStrategy": "UseIP",
                    "settings": {
                        "fragment": {
                            "packets": eff_packets,
                            "length": eff_length,
                            "interval": eff_interval,
                        }
                    },
                    "streamSettings": {"sockopt": {"tcpNoDelay": True, "tcpKeepAliveIdle": 100}},
                },
                {"protocol": "dns", "tag": "dns-out"},
            ],
            "routing": {
                "domainStrategy": "IPIfNonMatch",
                "rules": [
                    {"inboundTag": ["socks-in", "http-in"], "type": "field", "port": "53", "outboundTag": "dns-out"},
                    {"inboundTag": ["socks-in", "http-in"], "type": "field", "port": "0-65535", "outboundTag": "fragment-out"},
                ],
            },
            "stats": {},
        }

    return ServerProfile(
        protocol=ProtocolType.CUSTOM.value,
        remarks=remarks,
        raw_json=json.dumps(cfg, ensure_ascii=False, indent=2),
        extra={"youtube_mode": mode, "isp": isp, "clean_ip": eff_ip},
    )
