"""Mahsa Xray-core JSON configuration builder (port of V2rayConfigUtil.kt + MahsaNG v19 extensions)."""

from __future__ import annotations

import copy
import json
import random
import string
from pathlib import Path
from typing import Any

from mahsa.constants import (
    DEFAULT_API_PORT,
    FragmentMode,
    ProtocolType,
    RoutingMode,
    TAG_API,
    TAG_BLOCK,
    TAG_DIRECT,
    TAG_DNS,
    TAG_FRAGMENT,
    TAG_PROXY,
    TAG_WARP,
)
from mahsa.models import (
    AppSettings,
    FragmentSettings,
    RoutingConfig,
    ServerProfile,
    WarpProfile,
)


def _expand_random_subdomain(host: str) -> str:
    if not host:
        return host
    rand_str = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    if "{rand}" in host:
        return host.replace("{rand}", rand_str)
    if host.startswith("*."):
        return f"{rand_str}.{host[2:]}"
    return host


def _parse_reserved_bytes(reserved_str: str) -> list[int]:
    if not reserved_str:
        return [0, 0, 0]
    parts = [p.strip() for p in reserved_str.split(",") if p.strip()]
    out: list[int] = []
    for p in parts[:3]:
        try:
            out.append(max(0, min(255, int(p))))
        except ValueError:
            out.append(0)
    while len(out) < 3:
        out.append(0)
    return out


def _build_stream_settings(
    p: ServerProfile,
    settings: AppSettings,
    frag: FragmentSettings,
) -> dict[str, Any]:
    network = p.network or "tcp"
    stream: dict[str, Any] = {"network": network}

    effective_host = _expand_random_subdomain(frag.fake_host if frag.fake_host_enabled and frag.fake_host else p.host)
    effective_sni = _expand_random_subdomain(p.sni or effective_host or p.address)

    if network == "tcp":
        if p.header_type == "http":
            headers: dict[str, Any] = {}
            if effective_host:
                headers["Host"] = [h.strip() for h in effective_host.split(",") if h.strip()]
            stream["tcpSettings"] = {
                "header": {
                    "type": "http",
                    "request": {
                        "version": "1.1",
                        "method": "GET",
                        "path": [p.path or "/"],
                        "headers": headers,
                    },
                }
            }
    elif network == "ws":
        ws: dict[str, Any] = {"path": p.path or "/"}
        if effective_host:
            ws["headers"] = {"Host": effective_host}
            ws["host"] = effective_host
        stream["wsSettings"] = ws
    elif network == "httpupgrade":
        hu: dict[str, Any] = {"path": p.path or "/"}
        if effective_host:
            hu["host"] = effective_host
        stream["httpupgradeSettings"] = hu
    elif network in ("xhttp", "splithttp"):
        xh: dict[str, Any] = {"path": p.path or "/", "mode": p.xhttp_mode or "auto"}
        if effective_host:
            xh["host"] = effective_host
        stream["xhttpSettings" if network == "xhttp" else "splithttpSettings"] = xh
    elif network == "h2":
        stream["httpSettings"] = {
            "path": p.path or "/",
            "host": [h.strip() for h in effective_host.split(",") if h.strip()] if effective_host else [],
        }
    elif network == "grpc":
        stream["grpcSettings"] = {
            "serviceName": p.grpc_service_name or p.path or "",
            "multiMode": (p.grpc_mode == "multi"),
        }
    elif network == "kcp":
        stream["kcpSettings"] = {
            "mtu": 1350,
            "tti": 50,
            "uplinkCapacity": 12,
            "downlinkCapacity": 100,
            "congestion": False,
            "readBufferSize": 1,
            "writeBufferSize": 1,
            "header": {"type": p.header_type or "none"},
            **({"seed": p.kcp_seed} if p.kcp_seed else {}),
        }
    elif network == "quic":
        stream["quicSettings"] = {
            "security": p.quic_security or "none",
            "key": p.quic_key or "",
            "header": {"type": p.header_type or "none"},
        }

    # Security: TLS or REALITY
    if p.tls == "tls":
        stream["security"] = "tls"
        tls_obj: dict[str, Any] = {
            "allowInsecure": bool(p.allow_insecure or settings.allow_insecure),
            "serverName": effective_sni,
        }
        if p.fingerprint:
            tls_obj["fingerprint"] = p.fingerprint
        if p.alpn:
            tls_obj["alpn"] = [a.strip() for a in p.alpn.split(",") if a.strip()]
        stream["tlsSettings"] = tls_obj
    elif p.tls == "reality":
        stream["security"] = "reality"
        stream["realitySettings"] = {
            "show": False,
            "serverName": effective_sni,
            "fingerprint": p.fingerprint or "chrome",
            "publicKey": p.public_key,
            "shortId": p.short_id,
            "spiderX": p.spider_x or "/",
        }
    else:
        stream["security"] = "none"

    return stream


def _build_wireguard_outbound(
    tag: str,
    *,
    address: str,
    port: int,
    private_key: str,
    public_key: str,
    preshared_key: str = "",
    local_address: str = "172.16.0.2/32",
    reserved: str = "",
    mtu: int = 1280,
    keepalive: int = 0,
    wnoise: str = "",
    wnoisecount: str = "",
    wnoisedelay: str = "",
    wpayloadsize: str = "",
) -> dict[str, Any]:
    peer: dict[str, Any] = {
        "publicKey": public_key,
        "endpoint": f"{address}:{port}",
    }
    if preshared_key:
        peer["preSharedKey"] = preshared_key
    if keepalive > 0:
        peer["keepAlive"] = keepalive

    wg_settings: dict[str, Any] = {
        "secretKey": private_key,
        "address": [a.strip() for a in local_address.split(",") if a.strip()] or ["172.16.0.2/32"],
        "peers": [peer],
        "mtu": mtu or 1280,
        "reserved": _parse_reserved_bytes(reserved),
    }
    # Mahsa Xray-core WireGuard Noise extensions
    if wnoise:
        wg_settings["wnoise"] = wnoise
    if wnoisecount:
        wg_settings["wnoisecount"] = wnoisecount
    if wnoisedelay:
        wg_settings["wnoisedelay"] = wnoisedelay
    if wpayloadsize:
        wg_settings["wpayloadsize"] = wpayloadsize

    return {
        "tag": tag,
        "protocol": "wireguard",
        "settings": wg_settings,
    }


def build_proxy_outbound(
    p: ServerProfile,
    settings: AppSettings,
    frag: FragmentSettings,
    tag: str = TAG_PROXY,
) -> dict[str, Any]:
    proto = p.protocol_enum
    if proto == ProtocolType.VMESS:
        outbound: dict[str, Any] = {
            "tag": tag,
            "protocol": "vmess",
            "settings": {
                "vnext": [
                    {
                        "address": p.address,
                        "port": int(p.port),
                        "users": [
                            {
                                "id": p.user_id,
                                "alterId": int(p.alter_id),
                                "security": p.security or "auto",
                                "level": 8,
                            }
                        ],
                    }
                ]
            },
            "streamSettings": _build_stream_settings(p, settings, frag),
        }
    elif proto in (ProtocolType.VLESS, ProtocolType.MVLESS):
        outbound = {
            "tag": tag,
            "protocol": "vless",
            "settings": {
                "vnext": [
                    {
                        "address": p.address,
                        "port": int(p.port),
                        "users": [
                            {
                                "id": p.user_id,
                                "encryption": p.encryption or "none",
                                "flow": p.flow,
                                "level": 8,
                            }
                        ],
                    }
                ]
            },
            "streamSettings": _build_stream_settings(p, settings, frag),
        }
    elif proto == ProtocolType.TROJAN:
        outbound = {
            "tag": tag,
            "protocol": "trojan",
            "settings": {
                "servers": [
                    {
                        "address": p.address,
                        "port": int(p.port),
                        "password": p.password,
                        "flow": p.flow,
                        "level": 8,
                    }
                ]
            },
            "streamSettings": _build_stream_settings(p, settings, frag),
        }
    elif proto == ProtocolType.SHADOWSOCKS:
        outbound = {
            "tag": tag,
            "protocol": "shadowsocks",
            "settings": {
                "servers": [
                    {
                        "address": p.address,
                        "port": int(p.port),
                        "method": p.security or "aes-256-gcm",
                        "password": p.password,
                        "level": 8,
                    }
                ]
            },
            "streamSettings": _build_stream_settings(p, settings, frag),
        }
    elif proto == ProtocolType.SOCKS:
        server_entry: dict[str, Any] = {"address": p.address, "port": int(p.port)}
        if p.username or p.password:
            server_entry["users"] = [{"user": p.username, "pass": p.password, "level": 8}]
        outbound = {
            "tag": tag,
            "protocol": "socks",
            "settings": {"servers": [server_entry]},
        }
    elif proto == ProtocolType.WIREGUARD:
        outbound = _build_wireguard_outbound(
            tag,
            address=p.address,
            port=int(p.port),
            private_key=p.user_id,
            public_key=p.public_key,
            preshared_key=p.preshared_key,
            local_address=p.local_address,
            reserved=p.reserved,
            mtu=p.mtu,
            keepalive=p.keepalive,
            wnoise=p.wnoise,
            wnoisecount=p.wnoisecount,
            wnoisedelay=p.wnoisedelay,
            wpayloadsize=p.wpayloadsize,
        )
    else:
        raise ValueError(f"Protocol {proto.value} is not an Xray-native outbound.")

    # Apply Mux settings (not valid for WireGuard or XTLS Vision flow)
    if frag.mux_enabled and proto != ProtocolType.WIREGUARD and not p.flow:
        outbound["mux"] = {
            "enabled": True,
            "concurrency": max(1, int(frag.mux_concurrency)),
            "xudpConcurrency": max(1, int(frag.xudp_concurrency)),
            "xudpProxyUDP443": frag.xudp_proxy_udp443 or "reject",
        }
    elif proto != ProtocolType.WIREGUARD:
        outbound["mux"] = {"enabled": False}

    return outbound


def _split_rule_entries(entries: list[str]) -> tuple[list[str], list[str]]:
    domains: list[str] = []
    ips: list[str] = []
    for raw in entries:
        item = raw.strip().rstrip(",")
        if not item or item.startswith("#"):
            continue
        if item.startswith(("geoip:", "ext:geoip")) or _looks_like_ip_or_cidr(item):
            ips.append(item)
        else:
            domains.append(item)
    return domains, ips


def _looks_like_ip_or_cidr(value: str) -> bool:
    core = value.split("/", 1)[0]
    if ":" in core and all(c in "0123456789abcdefABCDEF:" for c in core):
        return True
    parts = core.split(".")
    if len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
        return True
    return False


def _build_routing_rules(
    routing: RoutingConfig,
    settings: AppSettings,
    assets_dir: Path | None = None,
) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []

    if settings.speed_enabled:
        rules.append({"type": "field", "inboundTag": [TAG_API], "outboundTag": TAG_API})

    if settings.local_dns_enabled:
        rules.append({"type": "field", "inboundTag": ["dns-in"], "outboundTag": TAG_DNS})

    has_c4u = bool(assets_dir and (assets_dir / "geosite_c4u.dat").exists())

    # Ads Block toggle
    if routing.ads_block_enabled:
        ad_domain = "ext:geosite_c4u.dat:category-ads-all" if has_c4u else "geosite:category-ads-all"
        rules.append({"type": "field", "domain": [ad_domain], "outboundTag": TAG_BLOCK})

    # Malicious Block toggle
    if routing.malicious_block_enabled:
        if has_c4u:
            rules.append(
                {
                    "type": "field",
                    "domain": [
                        "ext:geosite_c4u.dat:malware",
                        "ext:geosite_c4u.dat:phishing",
                        "ext:geosite_c4u.dat:cryptominers",
                    ],
                    "outboundTag": TAG_BLOCK,
                }
            )
            rules.append(
                {
                    "type": "field",
                    "ip": [
                        "ext:geoip_c4u.dat:malware",
                        "ext:geoip_c4u.dat:phishing",
                        "10.10.34.34",
                        "10.10.34.35",
                        "10.10.34.36",
                    ],
                    "outboundTag": TAG_BLOCK,
                }
            )
        else:
            rules.append(
                {
                    "type": "field",
                    "ip": ["10.10.34.34", "10.10.34.35", "10.10.34.36"],
                    "outboundTag": TAG_BLOCK,
                }
            )

    # Custom user rules: Block -> Proxy -> Direct
    for rule_list, tag in (
        (routing.block_rules, TAG_BLOCK),
        (routing.proxy_rules, TAG_PROXY),
        (routing.direct_rules, TAG_DIRECT),
    ):
        domains, ips = _split_rule_entries(rule_list)
        if domains:
            rules.append({"type": "field", "domain": domains, "outboundTag": tag})
        if ips:
            rules.append({"type": "field", "ip": ips, "outboundTag": tag})

    # Routing Mode rules
    mode = routing.routing_mode
    if mode in (RoutingMode.BYPASS_LAN.value, RoutingMode.BYPASS_LAN_MAINLAND.value):
        rules.append({"type": "field", "ip": ["geoip:private"], "outboundTag": TAG_DIRECT})
        rules.append({"type": "field", "domain": ["geosite:private"], "outboundTag": TAG_DIRECT})

    if mode in (RoutingMode.BYPASS_MAINLAND.value, RoutingMode.BYPASS_LAN_MAINLAND.value):
        ir_site = "ext:geosite_c4u.dat:ir" if has_c4u else "geosite:category-ir"
        ir_ip = "ext:geoip_c4u.dat:ir" if has_c4u else "geoip:ir"
        rules.append({"type": "field", "domain": ["regexp:.*\\.ir$", ir_site], "outboundTag": TAG_DIRECT})
        rules.append({"type": "field", "ip": [ir_ip], "outboundTag": TAG_DIRECT})

    if mode == RoutingMode.GLOBAL_DIRECT.value:
        rules.append({"type": "field", "port": "0-65535", "outboundTag": TAG_DIRECT})

    return rules


def _should_apply_fragment(profile: ServerProfile, frag: FragmentSettings) -> bool:
    if frag.mode == FragmentMode.OFF.value:
        return False
    if profile.protocol_enum == ProtocolType.WIREGUARD:
        return False
    if frag.mode == FragmentMode.TLS.value:
        return profile.tls in ("tls", "reality")
    if frag.mode == FragmentMode.NON_TLS.value:
        return profile.tls not in ("tls", "reality")
    return True  # generic


def build_xray_config(
    profile: ServerProfile,
    settings: AppSettings,
    routing: RoutingConfig,
    warp: WarpProfile | None = None,
    *,
    all_servers: list[ServerProfile] | None = None,
    socks_port: int | None = None,
    http_port: int | None = None,
    api_port: int | None = DEFAULT_API_PORT,
    enable_stats: bool | None = None,
    assets_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate a complete Xray-core JSON configuration dict for the given profile."""
    if profile.protocol_enum == ProtocolType.CUSTOM:
        raw = json.loads(profile.raw_json)
        if socks_port is not None or http_port is not None:
            for ib in raw.get("inbounds", []):
                if ib.get("protocol") == "socks" and socks_port is not None:
                    ib["port"] = socks_port
                elif ib.get("protocol") == "http" and http_port is not None:
                    ib["port"] = http_port
        return raw

    # Merge global FragmentSettings with optional per-profile override
    frag_dict = settings.fragment.to_dict()
    if profile.fragment_override:
        frag_dict.update({k: v for k, v in profile.fragment_override.items() if k in frag_dict})
    frag = FragmentSettings.from_dict(frag_dict)

    listen_addr = "0.0.0.0" if settings.proxy_sharing else "127.0.0.1"
    eff_socks = socks_port if socks_port is not None else settings.socks_port
    eff_http = http_port if http_port is not None else settings.http_port
    use_stats = settings.speed_enabled if enable_stats is None else enable_stats

    dest_override: list[str] = []
    if settings.sniffing_enabled:
        dest_override.extend(["http", "tls", "quic"])
    if settings.fake_dns_enabled:
        dest_override.append("fakedns")
    sniffing = {"enabled": bool(dest_override), "destOverride": dest_override}

    inbounds: list[dict[str, Any]] = [
        {
            "tag": "socks",
            "listen": listen_addr,
            "port": int(eff_socks),
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": True, "userLevel": 8},
            "sniffing": copy.deepcopy(sniffing),
        },
        {
            "tag": "http",
            "listen": listen_addr,
            "port": int(eff_http),
            "protocol": "http",
            "settings": {"userLevel": 8},
            "sniffing": copy.deepcopy(sniffing),
        },
    ]

    if settings.local_dns_enabled:
        inbounds.append(
            {
                "tag": "dns-in",
                "listen": "127.0.0.1",
                "port": int(settings.local_dns_port),
                "protocol": "dokodemo-door",
                "settings": {"address": settings.vpn_dns or "1.1.1.1", "port": 53, "network": "tcp,udp"},
            }
        )

    if use_stats and api_port:
        inbounds.append(
            {
                "tag": TAG_API,
                "listen": "127.0.0.1",
                "port": int(api_port),
                "protocol": "dokodemo-door",
                "settings": {"address": "127.0.0.1"},
            }
        )

    outbounds: list[dict[str, Any]] = []

    # Build primary outbound (or multi-hop Chain)
    if profile.protocol_enum == ProtocolType.CHAIN:
        server_map = {s.id: s for s in (all_servers or [])}
        hops = [server_map[cid] for cid in profile.chain_ids if cid in server_map]
        if not hops:
            raise ValueError("Chain config has no valid hop servers.")
        # Last hop is the exit ("proxy"), each hop dials the previous hop
        chain_outbounds: list[dict[str, Any]] = []
        for idx, hop in enumerate(hops):
            is_last = idx == len(hops) - 1
            hop_tag = TAG_PROXY if is_last else f"chain-hop-{idx}"
            ob = build_proxy_outbound(hop, settings, FragmentSettings(), tag=hop_tag)
            if idx > 0:
                ob.setdefault("streamSettings", {}).setdefault("sockopt", {})["dialerProxy"] = f"chain-hop-{idx - 1}"
            chain_outbounds.append(ob)
        # Put exit ("proxy") first so it's the default outbound
        outbounds.append(chain_outbounds[-1])
        outbounds.extend(chain_outbounds[:-1])
        entry_outbound = chain_outbounds[0]
    else:
        proxy_ob = build_proxy_outbound(profile, settings, frag, tag=TAG_PROXY)
        outbounds.append(proxy_ob)
        entry_outbound = proxy_ob

    # Apply Fragment outbound if enabled
    if _should_apply_fragment(profile, frag):
        frag_params: dict[str, Any] = {
            "packets": frag.packets or "tlshello",
            "length": frag.length or "10-20",
            "interval": frag.interval or "10-20",
        }
        if frag.max_split:
            frag_params["maxSplit"] = frag.max_split
        entry_outbound.setdefault("streamSettings", {}).setdefault("sockopt", {})["dialerProxy"] = TAG_FRAGMENT
        outbounds.append(
            {
                "tag": TAG_FRAGMENT,
                "protocol": "freedom",
                "settings": {"fragment": frag_params},
                "streamSettings": {"sockopt": {"tcpNoDelay": True, "tcpKeepAliveIdle": 100}},
            }
        )

    # Apply WARP Before / WARP After chaining if configured
    if warp and warp.is_configured and (frag.warp_before or frag.warp_after):
        warp_ob = _build_wireguard_outbound(
            TAG_WARP,
            address=warp.ip,
            port=warp.port,
            private_key=warp.private_key,
            public_key=warp.public_key,
            preshared_key=warp.preshared_key,
            local_address=warp.local_address,
            reserved=warp.reserved,
            mtu=warp.mtu,
            keepalive=warp.keepalive,
            wnoise=warp.wnoise,
            wnoisecount=warp.wnoisecount,
            wnoisedelay=warp.wnoisedelay,
            wpayloadsize=warp.wpayloadsize,
        )
        if frag.warp_before:
            # Entry outbound connects THROUGH WARP first
            entry_outbound.setdefault("streamSettings", {}).setdefault("sockopt", {})["dialerProxy"] = TAG_WARP
            outbounds.append(warp_ob)
        elif frag.warp_after:
            # Traffic exits THROUGH WARP, which connects via the main proxy outbound
            outbounds[0]["tag"] = "proxy-underlay"
            warp_ob["tag"] = TAG_PROXY
            warp_ob.setdefault("streamSettings", {}).setdefault("sockopt", {})["dialerProxy"] = "proxy-underlay"
            outbounds.insert(0, warp_ob)

    # Standard direct, block, dns outbounds
    outbounds.extend(
        [
            {"tag": TAG_DIRECT, "protocol": "freedom", "settings": {"domainStrategy": "UseIPv6" if settings.prefer_ipv6 else "UseIP"}},
            {"tag": TAG_BLOCK, "protocol": "blackhole", "settings": {"response": {"type": "http"}}},
            {"tag": TAG_DNS, "protocol": "dns"},
        ]
    )

    # DNS configuration
    dns_servers: list[Any] = []
    if settings.fake_dns_enabled:
        dns_servers.append("fakedns")
    if settings.remote_dns:
        dns_servers.append(settings.remote_dns)
    if settings.domestic_dns:
        dns_servers.append(
            {
                "address": settings.domestic_dns,
                "domains": ["geosite:private", "regexp:.*\\.ir$"],
            }
        )

    config: dict[str, Any] = {
        "log": {"loglevel": settings.log_level or "warning"},
        "inbounds": inbounds,
        "outbounds": outbounds,
        "routing": {
            "domainStrategy": routing.domain_strategy or "IPIfNonMatch",
            "rules": _build_routing_rules(routing, settings, assets_dir=assets_dir),
        },
        "dns": {
            "hosts": {"domain:googleapis.cn": "googleapis.com"},
            "servers": dns_servers or ["1.1.1.1"],
        },
    }

    if settings.fake_dns_enabled:
        config["fakedns"] = [{"ipPool": "198.18.0.0/15", "poolSize": 65535}]

    if use_stats:
        config["stats"] = {}
        config["api"] = {"tag": TAG_API, "services": ["StatsService"]}
        config["policy"] = {
            "levels": {"8": {"handshake": 4, "connIdle": 300, "uplinkOnly": 1, "downlinkOnly": 1}},
            "system": {
                "statsOutboundUplink": True,
                "statsOutboundDownlink": True,
            },
        }

    return config
