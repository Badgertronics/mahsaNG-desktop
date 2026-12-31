"""Core data models for MahsaNG Desktop."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from mahsa.constants import (
    ConnectionMode,
    DEFAULT_DOMESTIC_DNS,
    DEFAULT_HTTP_PORT,
    DEFAULT_LOCAL_DNS_PORT,
    DEFAULT_PSIPHON_HTTP_PORT,
    DEFAULT_PSIPHON_SOCKS_PORT,
    DEFAULT_REMOTE_DNS,
    DEFAULT_SOCKS_PORT,
    DEFAULT_VPN_DNS,
    DomainStrategy,
    FragmentMode,
    ProtocolType,
    RoutingMode,
)


def new_id() -> str:
    return uuid.uuid4().hex[:16]


@dataclass
class FragmentSettings:
    mode: str = FragmentMode.OFF.value  # off | tls | non_tls | generic
    packets: str = "tlshello"
    length: str = "10-20"
    interval: str = "10-20"
    max_split: str = ""
    fake_host_enabled: bool = False
    fake_host: str = ""
    mux_enabled: bool = False
    mux_concurrency: int = 8
    xudp_concurrency: int = 8
    xudp_proxy_udp443: str = "reject"
    warp_before: bool = False
    warp_after: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "FragmentSettings":
        if not data:
            return cls()
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


@dataclass
class WarpProfile:
    remarks: str = "Internal WARP"
    ip: str = "162.159.192.1"
    port: int = 2408
    public_key: str = "bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo="
    private_key: str = ""
    preshared_key: str = ""
    local_address: str = "172.16.0.2/32"
    reserved: str = "0,0,0"
    mtu: int = 1280
    keepalive: int = 0
    wnoise: str = "quic"
    wnoisecount: str = "15"
    wnoisedelay: str = "1-2"
    wpayloadsize: str = "5-10"
    license_key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "WarpProfile":
        if not data:
            return cls()
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    @property
    def is_configured(self) -> bool:
        return bool(self.private_key and self.public_key and self.ip and self.port)


@dataclass
class PsiphonSettings:
    socks_port: int = DEFAULT_PSIPHON_SOCKS_PORT
    http_port: int = DEFAULT_PSIPHON_HTTP_PORT
    country_code: str = "Auto"
    protocol: str = "auto"
    aggressive: str = "OFF"
    cdn_tls: bool = True
    cdn_quic: bool = True
    cdn_ips: str = ""
    cdn_sni: str = ""
    skip_cert_verify: bool = False
    use_builtin_configs: bool = True
    binary_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "PsiphonSettings":
        if not data:
            return cls()
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


@dataclass
class ServerProfile:
    id: str = field(default_factory=new_id)
    protocol: str = ProtocolType.VLESS.value
    remarks: str = "New Server"
    address: str = ""
    port: int = 443
    subscription_id: str = ""
    added_time: int = field(default_factory=lambda: int(time.time() * 1000))
    latency_ms: int = 0  # 0 = untested, -1 = failed, >0 = ms

    # Common Auth
    user_id: str = ""  # UUID (vmess/vless/mvless), password (trojan/ss/hysteria2), privateKey (wg)
    password: str = ""
    username: str = ""
    alter_id: int = 0
    security: str = "auto"  # vmess security / ss method
    encryption: str = "none"  # vless encryption
    flow: str = ""

    # Transport
    network: str = "tcp"
    header_type: str = "none"
    host: str = ""
    path: str = ""
    grpc_service_name: str = ""
    grpc_mode: str = "gun"
    xhttp_mode: str = "auto"
    quic_security: str = "none"
    quic_key: str = ""
    kcp_seed: str = ""

    # TLS / Reality
    tls: str = ""  # "", "tls", "reality"
    sni: str = ""
    fingerprint: str = ""
    alpn: str = ""
    allow_insecure: bool = True  # MahsaNG default: allowInsecure=true
    public_key: str = ""  # Reality pbk / WireGuard peer public key / DNSTT pubkey
    short_id: str = ""  # Reality sid
    spider_x: str = ""  # Reality spx

    # WireGuard / WARP & Mahsa Noise
    preshared_key: str = ""
    local_address: str = "172.16.0.2/32"
    reserved: str = ""
    mtu: int = 1280
    keepalive: int = 0
    wnoise: str = ""
    wnoisecount: str = ""
    wnoisedelay: str = ""
    wpayloadsize: str = ""

    # Per-server Fragment / Mux / WARP override (optional)
    fragment_override: dict[str, Any] = field(default_factory=dict)

    # Chain config (list of server IDs in hop order)
    chain_ids: list[str] = field(default_factory=list)

    # Custom JSON (for CUSTOM protocol)
    raw_json: str = ""

    # Protocol-specific extra fields (hysteria2, masque, psiphon, dnstt, masterdns, flowdriver, gooserelay, skirk, ss plugin)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ServerProfile":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    @property
    def protocol_enum(self) -> ProtocolType:
        try:
            return ProtocolType(self.protocol)
        except ValueError:
            return ProtocolType.CUSTOM

    def endpoint_display(self) -> str:
        if self.protocol == ProtocolType.CUSTOM.value:
            return "Custom Xray JSON"
        if self.protocol == ProtocolType.CHAIN.value:
            return f"{len(self.chain_ids)} hops"
        if not self.address:
            return self.protocol_enum.label
        host = f"[{self.address}]" if ":" in self.address and not self.address.startswith("[") else self.address
        return f"{host}:{self.port}"

    def dedupe_key(self) -> str:
        if self.protocol == ProtocolType.CUSTOM.value:
            return f"custom:{self.raw_json.strip()}"
        if self.protocol == ProtocolType.CHAIN.value:
            return f"chain:{','.join(self.chain_ids)}"
        return f"{self.protocol}:{self.address}:{self.port}:{self.user_id}:{self.password}:{self.network}:{self.path}:{self.sni}"


@dataclass
class SubscriptionItem:
    id: str = field(default_factory=new_id)
    remarks: str = "Subscription"
    url: str = ""
    enabled: bool = True
    filter_regex: str = ""
    auto_update_minutes: int = 0
    last_updated: int = 0
    added_time: int = field(default_factory=lambda: int(time.time() * 1000))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SubscriptionItem":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


@dataclass
class RoutingConfig:
    routing_mode: str = RoutingMode.BYPASS_LAN_MAINLAND.value
    domain_strategy: str = DomainStrategy.IP_IF_NON_MATCH.value
    ads_block_enabled: bool = False
    malicious_block_enabled: bool = False
    proxy_rules: list[str] = field(default_factory=list)
    direct_rules: list[str] = field(
        default_factory=lambda: [
            "domain:ir",
            "geosite:category-ir",
            "geosite:private",
            "geoip:ir",
            "geoip:private",
        ]
    )
    block_rules: list[str] = field(
        default_factory=lambda: [
            "10.10.34.34",
            "10.10.34.35",
            "10.10.34.36",
        ]
    )
    per_app_enabled: bool = False
    bypass_apps_mode: bool = True  # True = bypass listed apps; False = proxy only listed apps
    per_app_list: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "RoutingConfig":
        if not data:
            return cls()
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


@dataclass
class RotatingConfigSettings:
    enabled: bool = False
    subscription_id: str = ""  # "" = all servers
    interval_minutes: int = 15
    failover_enabled: bool = True
    check_interval_seconds: int = 60
    max_failures: int = 2
    test_url: str = "https://www.google.com/generate_204"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "RotatingConfigSettings":
        if not data:
            return cls()
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


@dataclass
class AppSettings:
    language: str = "en"  # "en" | "fa"
    theme: str = "dark"  # "dark" | "light"
    connection_mode: str = ConnectionMode.SYSTEM_PROXY.value
    selected_server_id: str = ""

    # Ports & Proxy
    socks_port: int = DEFAULT_SOCKS_PORT
    http_port: int = DEFAULT_HTTP_PORT
    local_dns_port: int = DEFAULT_LOCAL_DNS_PORT
    proxy_sharing: bool = False  # LAN sharing (0.0.0.0)
    sniffing_enabled: bool = True
    speed_enabled: bool = True
    allow_insecure: bool = True
    prefer_ipv6: bool = False

    # DNS
    local_dns_enabled: bool = False
    fake_dns_enabled: bool = False
    remote_dns: str = DEFAULT_REMOTE_DNS
    domestic_dns: str = DEFAULT_DOMESTIC_DNS
    vpn_dns: str = DEFAULT_VPN_DNS

    # Core & UI
    log_level: str = "warning"
    confirm_remove: bool = True
    minimize_to_tray: bool = True
    auto_connect_on_start: bool = False
    auto_check_updates: bool = True
    custom_xray_path: str = ""
    isp: str = "mci"
    remote_config_url: str = ""
    custom_sidecar_paths: dict[str, str] = field(default_factory=dict)

    # Nested MahsaNG feature settings
    fragment: FragmentSettings = field(default_factory=FragmentSettings)
    psiphon: PsiphonSettings = field(default_factory=PsiphonSettings)
    rotating: RotatingConfigSettings = field(default_factory=RotatingConfigSettings)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AppSettings":
        if not data:
            return cls()
        d = dict(data)
        frag = FragmentSettings.from_dict(d.pop("fragment", None))
        psi = PsiphonSettings.from_dict(d.pop("psiphon", None))
        rot = RotatingConfigSettings.from_dict(d.pop("rotating", None))
        valid = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**valid, fragment=frag, psiphon=psi, rotating=rot)
