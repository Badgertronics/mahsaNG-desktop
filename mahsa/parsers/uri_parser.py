"""Bidirectional URI parser and serializer for all MahsaNG / v2rayNG protocols."""

from __future__ import annotations

import base64
import json
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

from mahsa.constants import ProtocolType
from mahsa.models import ServerProfile

EXTRA_SCHEMES = {
    "masque": ProtocolType.MASQUE,
    "psiphon": ProtocolType.PSIPHON,
    "dnstt": ProtocolType.DNSTT,
    "masterdns": ProtocolType.MASTERDNS,
    "flowdriver": ProtocolType.FLOWDRIVER,
    "gooserelay": ProtocolType.GOOSERELAY,
    "skirk": ProtocolType.SKIRK,
    "chain": ProtocolType.CHAIN,
}


def _b64_decode(raw: str) -> str:
    s = raw.strip().replace("-", "+").replace("_", "/")
    pad = (-len(s)) % 4
    s += "=" * pad
    return base64.b64decode(s).decode("utf-8", errors="replace")


def _b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64url_encode(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def _qget(qs: dict[str, list[str]], key: str, default: str = "") -> str:
    vals = qs.get(key)
    return vals[0] if vals else default


def _parse_vmess(uri: str) -> ServerProfile:
    body = uri[len("vmess://") :].strip()
    if "@" in body and "{" not in body:
        # URI-style vmess fallback
        parsed = urlparse(uri)
        qs = parse_qs(parsed.query)
        return ServerProfile(
            protocol=ProtocolType.VMESS.value,
            remarks=unquote(parsed.fragment or "VMess"),
            address=parsed.hostname or "",
            port=parsed.port or 443,
            user_id=unquote(parsed.username or ""),
            security=_qget(qs, "encryption", "auto"),
            network=_qget(qs, "type", "tcp"),
            tls=_qget(qs, "security", ""),
            sni=_qget(qs, "sni", ""),
            host=_qget(qs, "host", ""),
            path=_qget(qs, "path", ""),
            fingerprint=_qget(qs, "fp", ""),
            alpn=_qget(qs, "alpn", ""),
        )

    decoded = _b64_decode(body)
    data = json.loads(decoded)
    return ServerProfile(
        protocol=ProtocolType.VMESS.value,
        remarks=str(data.get("ps") or "VMess"),
        address=str(data.get("add") or ""),
        port=int(data.get("port") or 443),
        user_id=str(data.get("id") or ""),
        alter_id=int(data.get("aid") or 0),
        security=str(data.get("scy") or "auto"),
        network=str(data.get("net") or "tcp"),
        header_type=str(data.get("type") or "none"),
        host=str(data.get("host") or ""),
        path=str(data.get("path") or ""),
        tls=str(data.get("tls") or ""),
        sni=str(data.get("sni") or ""),
        alpn=str(data.get("alpn") or ""),
        fingerprint=str(data.get("fp") or ""),
        allow_insecure=str(data.get("insecure", "1")).lower() in ("1", "true", "yes"),
    )


def _export_vmess(p: ServerProfile) -> str:
    payload = {
        "v": "2",
        "ps": p.remarks,
        "add": p.address,
        "port": str(p.port),
        "id": p.user_id,
        "aid": str(p.alter_id),
        "scy": p.security or "auto",
        "net": p.network or "tcp",
        "type": p.header_type or "none",
        "host": p.host,
        "path": p.path,
        "tls": p.tls,
        "sni": p.sni,
        "alpn": p.alpn,
        "fp": p.fingerprint,
    }
    return "vmess://" + _b64_encode(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


def _parse_vless_like(uri: str, protocol: ProtocolType) -> ServerProfile:
    parsed = urlparse(uri)
    qs = parse_qs(parsed.query)
    frag_override: dict[str, Any] = {}
    if _qget(qs, "fragment"):
        frag_override["raw_fragment"] = _qget(qs, "fragment")
    if _qget(qs, "noise"):
        frag_override["noise"] = _qget(qs, "noise")

    return ServerProfile(
        protocol=protocol.value,
        remarks=unquote(parsed.fragment or protocol.label),
        address=parsed.hostname or "",
        port=parsed.port or 443,
        user_id=unquote(parsed.username or ""),
        encryption=_qget(qs, "encryption", "none"),
        flow=_qget(qs, "flow", ""),
        network=_qget(qs, "type", "tcp"),
        header_type=_qget(qs, "headerType", "none"),
        host=_qget(qs, "host", ""),
        path=_qget(qs, "path", ""),
        grpc_service_name=_qget(qs, "serviceName", ""),
        grpc_mode=_qget(qs, "mode", "gun") if _qget(qs, "type") == "grpc" else "gun",
        xhttp_mode=_qget(qs, "mode", "auto") if _qget(qs, "type") in ("xhttp", "splithttp") else "auto",
        quic_security=_qget(qs, "quicSecurity", "none"),
        quic_key=_qget(qs, "key", ""),
        kcp_seed=_qget(qs, "seed", ""),
        tls=_qget(qs, "security", ""),
        sni=_qget(qs, "sni", ""),
        fingerprint=_qget(qs, "fp", ""),
        alpn=_qget(qs, "alpn", ""),
        public_key=_qget(qs, "pbk", ""),
        short_id=_qget(qs, "sid", ""),
        spider_x=_qget(qs, "spx", ""),
        allow_insecure=_qget(qs, "allowInsecure", "1").lower() in ("1", "true", "yes"),
        fragment_override=frag_override,
    )


def _export_vless_like(p: ServerProfile) -> str:
    params: dict[str, str] = {
        "encryption": p.encryption or "none",
        "type": p.network or "tcp",
    }
    if p.tls:
        params["security"] = p.tls
    if p.flow:
        params["flow"] = p.flow
    if p.sni:
        params["sni"] = p.sni
    if p.fingerprint:
        params["fp"] = p.fingerprint
    if p.alpn:
        params["alpn"] = p.alpn
    if p.host:
        params["host"] = p.host
    if p.path:
        params["path"] = p.path
    if p.header_type and p.header_type != "none":
        params["headerType"] = p.header_type
    if p.network == "grpc":
        if p.grpc_service_name:
            params["serviceName"] = p.grpc_service_name
        if p.grpc_mode:
            params["mode"] = p.grpc_mode
    elif p.network in ("xhttp", "splithttp"):
        if p.xhttp_mode:
            params["mode"] = p.xhttp_mode
    if p.public_key:
        params["pbk"] = p.public_key
    if p.short_id:
        params["sid"] = p.short_id
    if p.spider_x:
        params["spx"] = p.spider_x
    if p.allow_insecure:
        params["allowInsecure"] = "1"
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    scheme = p.protocol if p.protocol in ("vless", "mvless") else "vless"
    return f"{scheme}://{quote(p.user_id, safe='')}@{host}:{p.port}?{urlencode(params)}#{quote(p.remarks)}"


def _parse_trojan(uri: str) -> ServerProfile:
    parsed = urlparse(uri)
    qs = parse_qs(parsed.query)
    return ServerProfile(
        protocol=ProtocolType.TROJAN.value,
        remarks=unquote(parsed.fragment or "Trojan"),
        address=parsed.hostname or "",
        port=parsed.port or 443,
        password=unquote(parsed.username or ""),
        flow=_qget(qs, "flow", ""),
        network=_qget(qs, "type", "tcp"),
        header_type=_qget(qs, "headerType", "none"),
        host=_qget(qs, "host", ""),
        path=_qget(qs, "path", ""),
        grpc_service_name=_qget(qs, "serviceName", ""),
        grpc_mode=_qget(qs, "mode", "gun"),
        tls=_qget(qs, "security", "tls"),
        sni=_qget(qs, "sni", ""),
        fingerprint=_qget(qs, "fp", ""),
        alpn=_qget(qs, "alpn", ""),
        public_key=_qget(qs, "pbk", ""),
        short_id=_qget(qs, "sid", ""),
        allow_insecure=_qget(qs, "allowInsecure", "1").lower() in ("1", "true", "yes"),
    )


def _export_trojan(p: ServerProfile) -> str:
    params: dict[str, str] = {
        "security": p.tls or "tls",
        "type": p.network or "tcp",
    }
    if p.sni:
        params["sni"] = p.sni
    if p.fingerprint:
        params["fp"] = p.fingerprint
    if p.alpn:
        params["alpn"] = p.alpn
    if p.host:
        params["host"] = p.host
    if p.path:
        params["path"] = p.path
    if p.grpc_service_name:
        params["serviceName"] = p.grpc_service_name
    if p.flow:
        params["flow"] = p.flow
    if p.allow_insecure:
        params["allowInsecure"] = "1"
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    return f"trojan://{quote(p.password, safe='')}@{host}:{p.port}?{urlencode(params)}#{quote(p.remarks)}"


def _parse_shadowsocks(uri: str) -> ServerProfile:
    raw = uri[len("ss://") :]
    remarks = "Shadowsocks"
    if "#" in raw:
        raw, frag = raw.split("#", 1)
        remarks = unquote(frag) or remarks
    plugin = ""
    if "?" in raw:
        raw, query = raw.split("?", 1)
        qs = parse_qs(query)
        plugin = _qget(qs, "plugin", "")

    if "@" in raw:
        userinfo, hostport = raw.rsplit("@", 1)
        if ":" not in userinfo:
            userinfo = _b64_decode(userinfo)
        method, password = userinfo.split(":", 1)
    else:
        decoded = _b64_decode(raw)
        userinfo, hostport = decoded.rsplit("@", 1)
        method, password = userinfo.split(":", 1)

    parsed_hp = urlparse(f"ss://{hostport}")
    extra = {"plugin": plugin} if plugin else {}
    return ServerProfile(
        protocol=ProtocolType.SHADOWSOCKS.value,
        remarks=remarks,
        address=parsed_hp.hostname or "",
        port=parsed_hp.port or 8388,
        security=method,
        password=unquote(password),
        extra=extra,
    )


def _export_shadowsocks(p: ServerProfile) -> str:
    userinfo = _b64_encode(f"{p.security or 'aes-256-gcm'}:{p.password}")
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    query = ""
    if p.extra.get("plugin"):
        query = "?" + urlencode({"plugin": str(p.extra["plugin"])})
    return f"ss://{userinfo}@{host}:{p.port}{query}#{quote(p.remarks)}"


def _parse_socks(uri: str) -> ServerProfile:
    parsed = urlparse(uri)
    username = unquote(parsed.username or "")
    password = unquote(parsed.password or "")
    if username and not password and ":" not in username:
        try:
            dec = _b64_decode(username)
            if ":" in dec:
                username, password = dec.split(":", 1)
        except Exception:
            pass
    return ServerProfile(
        protocol=ProtocolType.SOCKS.value,
        remarks=unquote(parsed.fragment or "SOCKS"),
        address=parsed.hostname or "",
        port=parsed.port or 1080,
        username=username,
        password=password,
    )


def _export_socks(p: ServerProfile) -> str:
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    auth = ""
    if p.username or p.password:
        auth = _b64_encode(f"{p.username}:{p.password}") + "@"
    return f"socks://{auth}{host}:{p.port}#{quote(p.remarks)}"


def _parse_wireguard(uri: str) -> ServerProfile:
    parsed = urlparse(uri)
    qs = parse_qs(parsed.query)
    return ServerProfile(
        protocol=ProtocolType.WIREGUARD.value,
        remarks=unquote(parsed.fragment or "WireGuard"),
        address=parsed.hostname or "",
        port=parsed.port or 2408,
        user_id=unquote(parsed.username or _qget(qs, "privatekey", "")),
        public_key=_qget(qs, "publickey", ""),
        preshared_key=_qget(qs, "presharedkey", ""),
        local_address=_qget(qs, "address", "172.16.0.2/32"),
        reserved=_qget(qs, "reserved", ""),
        mtu=int(_qget(qs, "mtu", "1280") or 1280),
        keepalive=int(_qget(qs, "keepalive", "0") or 0),
        wnoise=_qget(qs, "wnoise", ""),
        wnoisecount=_qget(qs, "wnoisecount", ""),
        wnoisedelay=_qget(qs, "wnoisedelay", ""),
        wpayloadsize=_qget(qs, "wpayloadsize", ""),
    )


def _export_wireguard(p: ServerProfile) -> str:
    params: dict[str, str] = {}
    if p.public_key:
        params["publickey"] = p.public_key
    if p.preshared_key:
        params["presharedkey"] = p.preshared_key
    if p.local_address:
        params["address"] = p.local_address
    if p.reserved:
        params["reserved"] = p.reserved
    if p.mtu:
        params["mtu"] = str(p.mtu)
    if p.keepalive:
        params["keepalive"] = str(p.keepalive)
    if p.wnoise:
        params["wnoise"] = p.wnoise
    if p.wnoisecount:
        params["wnoisecount"] = p.wnoisecount
    if p.wnoisedelay:
        params["wnoisedelay"] = p.wnoisedelay
    if p.wpayloadsize:
        params["wpayloadsize"] = p.wpayloadsize
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    return f"wireguard://{quote(p.user_id, safe='')}@{host}:{p.port}?{urlencode(params)}#{quote(p.remarks)}"


def _parse_hysteria2(uri: str) -> ServerProfile:
    norm = uri.replace("hy2://", "hysteria2://", 1) if uri.startswith("hy2://") else uri
    parsed = urlparse(norm)
    qs = parse_qs(parsed.query)
    extra = {
        "obfs": _qget(qs, "obfs", ""),
        "obfs_password": _qget(qs, "obfs-password", ""),
        "mport": _qget(qs, "mport", ""),
        "up_mbps": _qget(qs, "upmbps", ""),
        "down_mbps": _qget(qs, "downmbps", ""),
        "pin_sha256": _qget(qs, "pinSHA256", ""),
    }
    return ServerProfile(
        protocol=ProtocolType.HYSTERIA2.value,
        remarks=unquote(parsed.fragment or "Hysteria2"),
        address=parsed.hostname or "",
        port=parsed.port or 443,
        password=unquote(parsed.username or ""),
        sni=_qget(qs, "sni", ""),
        allow_insecure=_qget(qs, "insecure", "0").lower() in ("1", "true", "yes"),
        extra=extra,
    )


def _export_hysteria2(p: ServerProfile) -> str:
    params: dict[str, str] = {}
    if p.sni:
        params["sni"] = p.sni
    if p.allow_insecure:
        params["insecure"] = "1"
    if p.extra.get("obfs"):
        params["obfs"] = str(p.extra["obfs"])
    if p.extra.get("obfs_password"):
        params["obfs-password"] = str(p.extra["obfs_password"])
    if p.extra.get("mport"):
        params["mport"] = str(p.extra["mport"])
    if p.extra.get("up_mbps"):
        params["upmbps"] = str(p.extra["up_mbps"])
    if p.extra.get("down_mbps"):
        params["downmbps"] = str(p.extra["down_mbps"])
    if p.extra.get("pin_sha256"):
        params["pinSHA256"] = str(p.extra["pin_sha256"])
    host = f"[{p.address}]" if ":" in p.address and not p.address.startswith("[") else p.address
    q = f"?{urlencode(params)}" if params else ""
    return f"hysteria2://{quote(p.password, safe='')}@{host}:{p.port}{q}#{quote(p.remarks)}"


def _parse_extra_scheme(uri: str, proto: ProtocolType) -> ServerProfile:
    parsed = urlparse(uri)
    qs = parse_qs(parsed.query)
    if _qget(qs, "payload"):
        data = json.loads(_b64_decode(_qget(qs, "payload")))
        prof = ServerProfile.from_dict(data)
        prof.protocol = proto.value
        return prof

    extra = {k: v[0] for k, v in qs.items()}
    return ServerProfile(
        protocol=proto.value,
        remarks=unquote(parsed.fragment or proto.label),
        address=parsed.hostname or "",
        port=parsed.port or 443,
        user_id=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        extra=extra,
    )


def _export_extra_scheme(p: ServerProfile) -> str:
    payload = _b64url_encode(json.dumps(p.to_dict(), ensure_ascii=False, separators=(",", ":")))
    host = p.address or "local"
    host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    return f"{p.protocol}://{host}:{p.port}?payload={payload}#{quote(p.remarks)}"


def parse_uri(raw: str) -> ServerProfile | None:
    text = raw.strip()
    if not text:
        return None

    # Unwrap v2rayng:// or mahsa:// deep links
    lower = text.lower()
    if lower.startswith(("v2rayng://", "mahsa://")):
        parsed = urlparse(text)
        qs = parse_qs(parsed.query)
        inner = _qget(qs, "url") or _qget(qs, "config")
        if inner:
            return parse_uri(unquote(inner))
        return None

    # Raw JSON config
    if text.startswith("{") and text.endswith("}"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and ("outbounds" in obj or "inbounds" in obj):
                remarks = str(obj.get("remarks") or "Custom JSON Config")
                return ServerProfile(
                    protocol=ProtocolType.CUSTOM.value,
                    remarks=remarks,
                    raw_json=json.dumps(obj, ensure_ascii=False, indent=2),
                )
        except json.JSONDecodeError:
            return None

    try:
        if lower.startswith("vmess://"):
            return _parse_vmess(text)
        if lower.startswith("vless://"):
            return _parse_vless_like(text, ProtocolType.VLESS)
        if lower.startswith("mvless://"):
            return _parse_vless_like(text, ProtocolType.MVLESS)
        if lower.startswith("trojan://"):
            return _parse_trojan(text)
        if lower.startswith("ss://"):
            return _parse_shadowsocks(text)
        if lower.startswith("socks://"):
            return _parse_socks(text)
        if lower.startswith(("wireguard://", "wg://")):
            return _parse_wireguard(text)
        if lower.startswith(("hysteria2://", "hy2://")):
            return _parse_hysteria2(text)
        for scheme, proto in EXTRA_SCHEMES.items():
            if lower.startswith(f"{scheme}://"):
                return _parse_extra_scheme(text, proto)
    except Exception:
        return None
    return None


def parse_batch(text: str) -> list[ServerProfile]:
    stripped = text.strip()
    if not stripped:
        return []

    # Check if single JSON document
    if stripped.startswith("{") and stripped.endswith("}"):
        prof = parse_uri(stripped)
        return [prof] if prof else []

    # Check if whole payload is base64-encoded subscription
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    if len(lines) == 1 and "://" not in lines[0]:
        try:
            decoded = _b64_decode(lines[0])
            if "://" in decoded:
                lines = [ln.strip() for ln in decoded.splitlines() if ln.strip()]
        except Exception:
            pass

    results: list[ServerProfile] = []
    for ln in lines:
        prof = parse_uri(ln)
        if prof:
            results.append(prof)
    return results


def export_uri(profile: ServerProfile) -> str:
    proto = profile.protocol_enum
    if proto == ProtocolType.VMESS:
        return _export_vmess(profile)
    if proto in (ProtocolType.VLESS, ProtocolType.MVLESS):
        return _export_vless_like(profile)
    if proto == ProtocolType.TROJAN:
        return _export_trojan(profile)
    if proto == ProtocolType.SHADOWSOCKS:
        return _export_shadowsocks(profile)
    if proto == ProtocolType.SOCKS:
        return _export_socks(profile)
    if proto == ProtocolType.WIREGUARD:
        return _export_wireguard(profile)
    if proto == ProtocolType.HYSTERIA2:
        return _export_hysteria2(profile)
    if proto == ProtocolType.CUSTOM:
        return profile.raw_json
    return _export_extra_scheme(profile)


def export_batch(profiles: list[ServerProfile]) -> str:
    exported = [export_uri(p) for p in profiles if p.protocol != ProtocolType.CUSTOM.value]
    return "\n".join(exported)
