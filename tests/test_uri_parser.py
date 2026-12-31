"""Tests for bidirectional URI parsing & exporting across all MahsaNG protocols."""

import base64
import json

from mahsa.constants import ProtocolType
from mahsa.models import ServerProfile
from mahsa.parsers.uri_parser import export_batch, export_uri, parse_batch, parse_uri


def test_vmess_roundtrip():
    payload = {
        "v": "2",
        "ps": "Tehran-CF",
        "add": "104.16.124.175",
        "port": "443",
        "id": "11111111-2222-3333-4444-555555555555",
        "aid": "0",
        "scy": "auto",
        "net": "ws",
        "type": "none",
        "host": "cdn.example.com",
        "path": "/ws",
        "tls": "tls",
        "sni": "cdn.example.com",
        "fp": "chrome",
    }
    uri = "vmess://" + base64.b64encode(json.dumps(payload).encode()).decode()
    prof = parse_uri(uri)
    assert prof is not None
    assert prof.protocol == ProtocolType.VMESS.value
    assert prof.remarks == "Tehran-CF"
    assert prof.address == "104.16.124.175"
    assert prof.port == 443
    assert prof.network == "ws"
    assert prof.tls == "tls"

    re_uri = export_uri(prof)
    prof2 = parse_uri(re_uri)
    assert prof2 is not None
    assert prof2.user_id == prof.user_id
    assert prof2.host == "cdn.example.com"


def test_vless_reality_and_mvless_roundtrip():
    uri = (
        "vless://aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee@1.2.3.4:443"
        "?encryption=none&flow=xtls-rprx-vision&security=reality&sni=www.google.com"
        "&fp=chrome&pbk=PUBKEY123&sid=ab12&spx=%2F&type=tcp#Reality-DE"
    )
    prof = parse_uri(uri)
    assert prof is not None
    assert prof.protocol == ProtocolType.VLESS.value
    assert prof.tls == "reality"
    assert prof.public_key == "PUBKEY123"
    assert prof.short_id == "ab12"
    assert prof.flow == "xtls-rprx-vision"

    out = export_uri(prof)
    prof2 = parse_uri(out)
    assert prof2 is not None
    assert prof2.public_key == "PUBKEY123"
    assert prof2.remarks == "Reality-DE"

    mv = parse_uri(uri.replace("vless://", "mvless://", 1))
    assert mv is not None
    assert mv.protocol == ProtocolType.MVLESS.value
    assert export_uri(mv).startswith("mvless://")


def test_trojan_ss_socks_hysteria2_roundtrip():
    trojan = parse_uri("trojan://secretpass@example.org:443?security=tls&sni=example.org&type=ws&path=%2Ft#MyTrojan")
    assert trojan is not None and trojan.password == "secretpass" and trojan.network == "ws"
    assert parse_uri(export_uri(trojan)).password == "secretpass"

    ss_userinfo = base64.b64encode(b"2022-blake3-aes-256-gcm:mykey123").decode()
    ss = parse_uri(f"ss://{ss_userinfo}@5.6.7.8:8388#SS2022")
    assert ss is not None and ss.security == "2022-blake3-aes-256-gcm" and ss.password == "mykey123"
    assert parse_uri(export_uri(ss)).security == "2022-blake3-aes-256-gcm"

    socks = parse_uri("socks://dXNlcjpwYXNz@127.0.0.1:1080#LocalSocks")
    assert socks is not None and socks.username == "user" and socks.password == "pass"

    hy2 = parse_uri("hy2://pw123@hy.example.com:8443?sni=hy.example.com&obfs=salamander&obfs-password=opw&insecure=1#HY2")
    assert hy2 is not None and hy2.protocol == ProtocolType.HYSTERIA2.value
    assert hy2.extra["obfs"] == "salamander"
    assert parse_uri(export_uri(hy2)).extra["obfs_password"] == "opw"


def test_wireguard_noise_and_extra_protocols_roundtrip():
    wg_uri = (
        "wireguard://PRIVKEY=@162.159.192.1:2408"
        "?publickey=PUBKEY=&address=172.16.0.2/32&reserved=12,34,56&mtu=1280"
        "&wnoise=quic&wnoisecount=15&wnoisedelay=1-2&wpayloadsize=5-10#WARP-Noise"
    )
    wg = parse_uri(wg_uri)
    assert wg is not None
    assert wg.protocol == ProtocolType.WIREGUARD.value
    assert wg.wnoise == "quic"
    assert wg.wnoisecount == "15"
    assert wg.reserved == "12,34,56"
    wg2 = parse_uri(export_uri(wg))
    assert wg2 is not None and wg2.wnoise == "quic" and wg2.wpayloadsize == "5-10"

    for proto in (
        ProtocolType.MASQUE,
        ProtocolType.PSIPHON,
        ProtocolType.DNSTT,
        ProtocolType.MASTERDNS,
        ProtocolType.FLOWDRIVER,
        ProtocolType.GOOSERELAY,
        ProtocolType.SKIRK,
    ):
        p = ServerProfile(protocol=proto.value, remarks=f"Test-{proto.value}", address="1.1.1.1", port=443, extra={"k": "v"})
        rt = parse_uri(export_uri(p))
        assert rt is not None
        assert rt.protocol == proto.value
        assert rt.extra.get("k") == "v"


def test_batch_base64_and_wrapper_and_custom_json():
    raw_lines = "vless://id1@a.com:443?security=tls#S1\ntrojan://pw@b.com:443#S2"
    b64 = base64.b64encode(raw_lines.encode()).decode()
    items = parse_batch(b64)
    assert len(items) == 2
    assert export_batch(items).count("://") == 2

    wrapped = parse_uri("v2rayng://install-config?url=trojan%3A%2F%2Fpw%40b.com%3A443%23Wrapped")
    assert wrapped is not None and wrapped.remarks == "Wrapped"

    custom = parse_uri(json.dumps({"remarks": "MyCustom", "inbounds": [], "outbounds": []}))
    assert custom is not None and custom.protocol == ProtocolType.CUSTOM.value
