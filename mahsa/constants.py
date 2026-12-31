"""Constants, enums, defaults, and MahsaNG / Xray-core reference tables."""

from __future__ import annotations

import sys
from enum import Enum
from pathlib import Path


def get_bundled_assets_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        cand = Path(sys._MEIPASS) / "assets"
        if cand.is_dir():
            return cand
    return Path(__file__).resolve().parent.parent / "assets"


class ProtocolType(str, Enum):
    VMESS = "vmess"
    VLESS = "vless"
    MVLESS = "mvless"
    TROJAN = "trojan"
    SHADOWSOCKS = "shadowsocks"
    SOCKS = "socks"
    WIREGUARD = "wireguard"
    HYSTERIA2 = "hysteria2"
    MASQUE = "masque"
    PSIPHON = "psiphon"
    DNSTT = "dnstt"
    MASTERDNS = "masterdns"
    FLOWDRIVER = "flowdriver"
    GOOSERELAY = "gooserelay"
    SKIRK = "skirk"
    CHAIN = "chain"
    CUSTOM = "custom"

    @property
    def label(self) -> str:
        labels = {
            "vmess": "VMess",
            "vless": "VLESS",
            "mvless": "MVLESS",
            "trojan": "Trojan",
            "shadowsocks": "Shadowsocks",
            "socks": "SOCKS",
            "wireguard": "WireGuard",
            "hysteria2": "Hysteria2",
            "masque": "MASQUE",
            "psiphon": "Psiphon",
            "dnstt": "DNSTT",
            "masterdns": "MasterDNS",
            "flowdriver": "FlowDriver",
            "gooserelay": "GooseRelay",
            "skirk": "Skirk",
            "chain": "Chain",
            "custom": "Custom JSON",
        }
        return labels.get(self.value, self.value.upper())

    @property
    def is_xray_native(self) -> bool:
        return self in {
            ProtocolType.VMESS,
            ProtocolType.VLESS,
            ProtocolType.MVLESS,
            ProtocolType.TROJAN,
            ProtocolType.SHADOWSOCKS,
            ProtocolType.SOCKS,
            ProtocolType.WIREGUARD,
            ProtocolType.HYSTERIA2,
            ProtocolType.MASQUE,
            ProtocolType.DNSTT,
            ProtocolType.CHAIN,
            ProtocolType.CUSTOM,
        }


class RoutingMode(str, Enum):
    GLOBAL_PROXY = "0"
    BYPASS_LAN = "1"
    BYPASS_MAINLAND = "2"
    BYPASS_LAN_MAINLAND = "3"
    GLOBAL_DIRECT = "4"


class ConnectionMode(str, Enum):
    SYSTEM_PROXY = "system_proxy"
    TUN_VPN = "tun_vpn"
    PROXY_ONLY = "proxy_only"


class FragmentMode(str, Enum):
    OFF = "off"
    TLS = "tls"
    NON_TLS = "non_tls"
    GENERIC = "generic"


class DomainStrategy(str, Enum):
    AS_IS = "AsIs"
    IP_IF_NON_MATCH = "IPIfNonMatch"
    IP_ON_DEMAND = "IPOnDemand"


# Default Ports (matching MahsaNG AppConfig.kt & BackServ.kt)
DEFAULT_SOCKS_PORT = 10808
DEFAULT_HTTP_PORT = 10809
DEFAULT_LOCAL_DNS_PORT = 10853
DEFAULT_API_PORT = 10085
DEFAULT_TLS_FRAGMENT_PORT = 2500
DEFAULT_HTTPS_FRAGMENT_PORT = 4500
DEFAULT_PSIPHON_SOCKS_PORT = 10810
DEFAULT_PSIPHON_HTTP_PORT = 10811

# Default DNS
DEFAULT_REMOTE_DNS = "https://cloudflare-dns.com/dns-query"
DEFAULT_DOMESTIC_DNS = "1.1.1.1"
DEFAULT_VPN_DNS = "1.1.1.1"

# Outbound tags
TAG_PROXY = "proxy"
TAG_DIRECT = "direct"
TAG_BLOCK = "block"
TAG_FRAGMENT = "fragment"
TAG_WARP = "warp"
TAG_DNS = "dns-out"
TAG_API = "api"

# Security / Transport / TLS option lists (matching arrays.xml)
VMESS_SECURITIES = ["auto", "aes-128-gcm", "chacha20-poly1305", "none", "zero"]
SS_METHODS = [
    "aes-256-gcm",
    "aes-128-gcm",
    "chacha20-poly1305",
    "chacha20-ietf-poly1305",
    "xchacha20-poly1305",
    "xchacha20-ietf-poly1305",
    "none",
    "plain",
    "2022-blake3-aes-128-gcm",
    "2022-blake3-aes-256-gcm",
    "2022-blake3-chacha20-poly1305",
]
NETWORKS = ["tcp", "kcp", "ws", "httpupgrade", "xhttp", "splithttp", "h2", "quic", "grpc"]
XHTTP_MODES = ["auto", "packet-up", "stream-up", "stream-one"]
HEADER_TYPES_TCP = ["none", "http"]
HEADER_TYPES_KCP_QUIC = ["none", "srtp", "utp", "wechat-video", "dtls", "wireguard"]
GRPC_MODES = ["gun", "multi"]
STREAM_SECURITIES = ["", "tls", "reality"]
UTLS_FINGERPRINTS = [
    "",
    "chrome",
    "firefox",
    "safari",
    "ios",
    "android",
    "edge",
    "360",
    "qq",
    "random",
    "randomized",
]
ALPN_PRESETS = ["", "h3", "h2", "http/1.1", "h3,h2,http/1.1", "h3,h2", "h2,http/1.1"]
XTLS_FLOWS = ["", "xtls-rprx-vision", "xtls-rprx-vision-udp443"]
LOG_LEVELS = ["debug", "info", "warning", "error", "none"]
XUDP_QUIC_MODES = ["reject", "allow", "skip"]

# ISP Presets (matching MahsaNG GFW_setting_Activity & GFW_youtube_config_Activity)
ISP_PRESETS: dict[str, dict[str, object]] = {
    "mci": {
        "name": "MCI (Hamrah-e Aval)",
        "packets": "tlshello",
        "length": "10-20",
        "interval": "10-20",
        "num_fragment": 77,
        "fragment_sleep": 0.005,
        "doh": "https://cloudflare-dns.com/dns-query",
        "clean_ip": "162.159.135.42",
    },
    "irancell": {
        "name": "Irancell (MTN)",
        "packets": "tlshello",
        "length": "10-30",
        "interval": "10-20",
        "num_fragment": 87,
        "fragment_sleep": 0.005,
        "doh": "https://cloudflare-dns.com/dns-query",
        "clean_ip": "162.159.136.42",
    },
    "rightel": {
        "name": "Rightel",
        "packets": "tlshello",
        "length": "10-25",
        "interval": "10-25",
        "num_fragment": 65,
        "fragment_sleep": 0.006,
        "doh": "https://cloudflare-dns.com/dns-query",
        "clean_ip": "104.16.124.175",
    },
    "shatel": {
        "name": "Shatel",
        "packets": "tlshello",
        "length": "20-50",
        "interval": "10-20",
        "num_fragment": 50,
        "fragment_sleep": 0.004,
        "doh": "https://dns.google/resolve",
        "clean_ip": "104.18.155.42",
    },
    "mokhaberat": {
        "name": "Mokhaberat (TCI)",
        "packets": "tlshello",
        "length": "10-20",
        "interval": "10-30",
        "num_fragment": 77,
        "fragment_sleep": 0.008,
        "doh": "https://cloudflare-dns.com/dns-query",
        "clean_ip": "172.67.73.38",
    },
    "other": {
        "name": "Other / General",
        "packets": "tlshello",
        "length": "10-20",
        "interval": "10-20",
        "num_fragment": 60,
        "fragment_sleep": 0.005,
        "doh": "https://cloudflare-dns.com/dns-query",
        "clean_ip": "162.159.135.42",
    },
}

# Psiphon Regions & Protocols (matching GFW_psiphonSettings_Activity)
PSIPHON_COUNTRIES = [
    ("Auto", "Best Performance (Auto)", "🌐"),
    ("US", "United States", "🇺🇸"),
    ("DE", "Germany", "🇩🇪"),
    ("NL", "Netherlands", "🇳🇱"),
    ("GB", "United Kingdom", "🇬🇧"),
    ("FR", "France", "🇫🇷"),
    ("CA", "Canada", "🇨🇦"),
    ("SG", "Singapore", "🇸🇬"),
    ("JP", "Japan", "🇯🇵"),
    ("SE", "Sweden", "🇸🇪"),
    ("CH", "Switzerland", "🇨🇭"),
    ("AT", "Austria", "🇦🇹"),
    ("BE", "Belgium", "🇧🇪"),
    ("CZ", "Czech Republic", "🇨🇿"),
    ("ES", "Spain", "🇪🇸"),
    ("FI", "Finland", "🇫🇮"),
    ("IT", "Italy", "🇮🇹"),
    ("NO", "Norway", "🇳🇴"),
    ("PL", "Poland", "🇵🇱"),
    ("RO", "Romania", "🇷🇴"),
    ("AU", "Australia", "🇦🇺"),
]
PSIPHON_PROTOCOLS = [
    "auto",
    "SSH",
    "OSSH",
    "FRONTED-MEEK-OSSH",
    "FRONTED-MEEK-HTTP-OSSH",
    "UNFRONTED-MEEK-OSSH",
    "UNFRONTED-MEEK-HTTPS-OSSH",
    "QUIC-OSSH",
    "TAPDANCE-OSSH",
    "CONJURE-OSSH",
]

# Iran GFW poisoned DNS IPs
POISONED_DNS_IPS = {"10.10.34.34", "10.10.34.35", "10.10.34.36"}

# Cloudflare default CIDR ranges for Clean IP Scanner
CLOUDFLARE_CIDRS = [
    "104.16.0.0/13",
    "104.24.0.0/14",
    "162.159.128.0/17",
    "172.64.0.0/13",
    "188.114.96.0/22",
    "141.101.64.0/18",
]

# Public DNS list for DNS Scanner
DEFAULT_DNS_SCAN_LIST = [
    ("Cloudflare", "1.1.1.1", "https://cloudflare-dns.com/dns-query"),
    ("Cloudflare Alt", "1.0.0.1", "https://1.0.0.1/dns-query"),
    ("Google", "8.8.8.8", "https://dns.google/resolve"),
    ("Google Alt", "8.8.4.4", "https://8.8.4.4/resolve"),
    ("Quad9", "9.9.9.9", "https://dns.quad9.net/dns-query"),
    ("AdGuard", "94.140.14.14", "https://dns.adguard-dns.com/dns-query"),
    ("OpenDNS", "208.67.222.222", "https://doh.opendns.com/dns-query"),
    ("NextDNS", "45.90.28.0", "https://dns.nextdns.io/dns-query"),
    ("Mullvad", "194.242.2.2", "https://dns.mullvad.net/dns-query"),
    ("ControlD", "76.76.2.0", "https://freedns.controld.com/p0"),
    ("Shecan (IR)", "178.22.122.100", ""),
    ("403.online (IR)", "10.202.10.202", ""),
]

# Upstream URLs
MAHSA_XRAY_RELEASES_API = "https://api.github.com/repos/GFW-knocker/Xray-core/releases/latest"
APP_RELEASES_API = "https://api.github.com/repos/Badgertronics/mahsaNG-desktop/releases/latest"
TUN2SOCKS_RELEASES_API = "https://api.github.com/repos/xjasonlyu/tun2socks/releases/latest"
GEO_LOYALSOLDIER_BASE = "https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/"
GEO_C4U_BASE = "https://github.com/chocolate4u/Iran-v2ray-rules/releases/latest/download/"
ANNOUNCEMENT_TXT_URL = "https://raw.githubusercontent.com/GFW-knocker/MahsaNG/master/txt_announcement.txt"
ANNOUNCEMENT_HTML_URL = "https://raw.githubusercontent.com/GFW-knocker/MahsaNG/master/web_announcement.html"

# Verified live public community free config sources on GitHub
DEFAULT_FREE_CONFIG_SOURCES = [
    {
        "name": "Barry-far V2ray-config (All Configs)",
        "url": "https://raw.githubusercontent.com/barry-far/V2ray-config/main/All_Configs_Sub.txt",
        "enabled": True,
    },
    {
        "name": "Barry-far V2ray-config (Sub1)",
        "url": "https://raw.githubusercontent.com/barry-far/V2ray-config/main/Sub1.txt",
        "enabled": True,
    },
    {
        "name": "SoliSpirit v2ray-configs (All)",
        "url": "https://raw.githubusercontent.com/SoliSpirit/v2ray-configs/main/all_configs.txt",
        "enabled": True,
    },
    {
        "name": "Mahdibland V2RayAggregator (Merge)",
        "url": "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt",
        "enabled": True,
    },
    {
        "name": "MatinGhanbari v2ray-configs (All)",
        "url": "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/v2ray/all_sub.txt",
        "enabled": True,
    },
    {
        "name": "ALIILAPRO v2rayNG-Config",
        "url": "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/sub.txt",
        "enabled": True,
    },
    {
        "name": "Surfboardv2ray TGParse (VLESS)",
        "url": "https://raw.githubusercontent.com/Surfboardv2ray/TGParse/main/splitted/vless",
        "enabled": True,
    },
    {
        "name": "F0rc3Run Best-Results",
        "url": "https://raw.githubusercontent.com/F0rc3Run/F0rc3Run/main/Best-Results/proxies.txt",
        "enabled": True,
    },
    {
        "name": "Arshiacomplus v2rayExtractor (Mix)",
        "url": "https://raw.githubusercontent.com/arshiacomplus/v2rayExtractor/main/mix/sub.html",
        "enabled": True,
    },
    {
        "name": "Peasoft NoMoreWalls",
        "url": "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list_raw.txt",
        "enabled": True,
    },
    {
        "name": "Roosterkid OpenProxyList (V2Ray)",
        "url": "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt",
        "enabled": False,
    },
    {
        "name": "MrPooyaX Shenzo",
        "url": "https://raw.githubusercontent.com/MrPooyaX/VpnsFucking/main/Shenzo.txt",
        "enabled": False,
    },
]

# Public Telegram MTProto proxy sources
DEFAULT_TELEGRAM_PROXY_SOURCES = [
    "https://raw.githubusercontent.com/hookzof/socks5_list/master/tg/mtproto.json",
    "https://raw.githubusercontent.com/ALIILAPRO/MTProtoProxy/main/mtproto.txt",
]

# Bypass private IP list for TUN mode
PRIVATE_CIDRS = [
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "224.0.0.0/4",
    "240.0.0.0/4",
]
