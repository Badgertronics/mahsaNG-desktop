"""Tests for Mahsa Xray-core JSON config builder (Fragment, FakeHost, Mux, WARP, Chain, Routing)."""

from mahsa.constants import FragmentMode, ProtocolType, RoutingMode
from mahsa.core.config_builder import build_xray_config
from mahsa.models import AppSettings, FragmentSettings, RoutingConfig, ServerProfile, WarpProfile


def _sample_vless() -> ServerProfile:
    return ServerProfile(
        id="srv1",
        protocol=ProtocolType.VLESS.value,
        remarks="Sample VLESS",
        address="104.16.124.175",
        port=443,
        user_id="11111111-2222-3333-4444-555555555555",
        network="ws",
        host="real.example.com",
        path="/ws",
        tls="tls",
        sni="real.example.com",
    )


def test_fragment_fakehost_and_mux_injection():
    settings = AppSettings(
        fragment=FragmentSettings(
            mode=FragmentMode.TLS.value,
            packets="tlshello",
            length="10-20",
            interval="10-20",
            fake_host_enabled=True,
            fake_host="{rand}.fake.example.com",
            mux_enabled=True,
            mux_concurrency=8,
        )
    )
    cfg = build_xray_config(_sample_vless(), settings, RoutingConfig())
    outbounds = {o["tag"]: o for o in cfg["outbounds"]}
    assert "fragment" in outbounds
    assert outbounds["fragment"]["settings"]["fragment"]["packets"] == "tlshello"
    assert outbounds["proxy"]["streamSettings"]["sockopt"]["dialerProxy"] == "fragment"
    ws_host = outbounds["proxy"]["streamSettings"]["wsSettings"]["host"]
    assert ws_host.endswith(".fake.example.com") and "{rand}" not in ws_host
    assert outbounds["proxy"]["mux"]["enabled"] is True
    assert outbounds["proxy"]["mux"]["concurrency"] == 8


def test_wireguard_noise_and_warp_after_chaining():
    warp = WarpProfile(
        ip="162.159.192.1",
        port=2408,
        private_key="PRIVKEY",
        public_key="PUBKEY",
        reserved="10,20,30",
        wnoise="quic",
        wnoisecount="15",
        wnoisedelay="1-2",
        wpayloadsize="5-10",
    )
    settings = AppSettings(fragment=FragmentSettings(warp_after=True))
    cfg = build_xray_config(_sample_vless(), settings, RoutingConfig(), warp=warp)
    # WARP After: first outbound (tag="proxy") is WireGuard dialing "proxy-underlay"
    first = cfg["outbounds"][0]
    assert first["tag"] == "proxy"
    assert first["protocol"] == "wireguard"
    assert first["settings"]["wnoise"] == "quic"
    assert first["settings"]["reserved"] == [10, 20, 30]
    assert first["streamSettings"]["sockopt"]["dialerProxy"] == "proxy-underlay"


def test_chain_multihop_and_routing_blockers():
    hop1 = _sample_vless()
    hop1.id = "hop1"
    hop2 = ServerProfile(
        id="hop2",
        protocol=ProtocolType.TROJAN.value,
        remarks="Exit Trojan",
        address="exit.example.com",
        port=443,
        password="pw",
        tls="tls",
    )
    chain = ServerProfile(id="ch1", protocol=ProtocolType.CHAIN.value, remarks="2-Hop", chain_ids=["hop1", "hop2"])
    routing = RoutingConfig(
        routing_mode=RoutingMode.BYPASS_LAN_MAINLAND.value,
        ads_block_enabled=True,
        malicious_block_enabled=True,
    )
    settings = AppSettings(fake_dns_enabled=True, local_dns_enabled=True, proxy_sharing=True)
    cfg = build_xray_config(chain, settings, routing, all_servers=[hop1, hop2])

    assert cfg["inbounds"][0]["listen"] == "0.0.0.0"
    assert "fakedns" in cfg
    outbounds = {o["tag"]: o for o in cfg["outbounds"]}
    assert outbounds["proxy"]["protocol"] == "trojan"
    assert outbounds["proxy"]["streamSettings"]["sockopt"]["dialerProxy"] == "chain-hop-0"
    assert "chain-hop-0" in outbounds

    rule_str = str(cfg["routing"]["rules"])
    assert "category-ads-all" in rule_str
    assert "10.10.34.34" in rule_str


def test_missing_geo_assets_never_emits_geo_rules(tmp_path):
    empty_assets = tmp_path / "empty_assets"
    empty_assets.mkdir()
    routing = RoutingConfig(
        routing_mode=RoutingMode.BYPASS_LAN_MAINLAND.value,
        ads_block_enabled=True,
        malicious_block_enabled=True,
    )
    cfg = build_xray_config(_sample_vless(), AppSettings(), routing, assets_dir=empty_assets)
    dumped = str(cfg)
    assert "geosite:" not in dumped
    assert "geoip:" not in dumped
    assert "192.168.0.0/16" in dumped
