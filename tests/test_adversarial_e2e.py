"""Adversarial E2E tests: real Mahsa Xray-core validation, async connect/disconnect, sorting, shortcuts, crash safety."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from mahsa.constants import ConnectionMode, FragmentMode, ProtocolType, RoutingMode
from mahsa.core.config_builder import build_xray_config
from mahsa.crash_logger import clear_crash_log, log_exception, read_crash_log
from mahsa.models import AppSettings, FragmentSettings, RoutingConfig, ServerProfile, WarpProfile
from mahsa.services.free_configs import fetch_free_configs
from mahsa.services.warp_service import build_masque_profile, generate_wireguard_keypair
from mahsa.services.youtube_service import build_youtube_serverless_profile
from mahsa.storage import StorageManager, get_default_data_dir
from mahsa.ui.dialogs.free_config_dialog import FreeAndRotatingDialog
from mahsa.ui.dialogs.info_dialogs import UpdateCoreAndGfwDialog
from mahsa.ui.main_window import ConnState, MainWindow


def _find_installed_xray() -> Path | None:
    exe = "xray.exe" if sys.platform == "win32" else "xray"
    cand = get_default_data_dir() / "bin" / exe
    return cand if cand.is_file() else None


def _run_xray_test(xray: Path, cfg: dict, tmp_path: Path, name: str) -> None:
    cfg_file = tmp_path / f"{name}.json"
    cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    env = os.environ.copy()
    assets = get_default_data_dir() / "assets"
    if assets.is_dir():
        env["XRAY_LOCATION_ASSET"] = str(assets)
    res = subprocess.run(
        [str(xray), "run", "-test", "-c", str(cfg_file)],
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
    )
    out = res.stdout + "\n" + res.stderr
    assert res.returncode == 0, f"Xray rejected '{name}' config:\n{out}\nJSON:\n{cfg_file.read_text()}"
    assert "Configuration OK" in out, f"Missing 'Configuration OK' for '{name}':\n{out}"


@pytest.mark.skipif(_find_installed_xray() is None, reason="Mahsa Xray-core binary not installed locally")
def test_real_xray_validates_all_native_protocols(tmp_path):
    xray = _find_installed_xray()
    assert xray is not None
    wg_priv, wg_pub = generate_wireguard_keypair()
    warp = WarpProfile(
        ip="162.159.192.1",
        port=2408,
        private_key=wg_priv,
        public_key=wg_pub,
        reserved="1,2,3",
        wnoise="quic",
        wnoisecount="15",
        wnoisedelay="1-2",
        wpayloadsize="5-10",
    )
    settings = AppSettings(socks_port=28108, http_port=28109)
    routing = RoutingConfig(routing_mode=RoutingMode.BYPASS_LAN_MAINLAND.value, ads_block_enabled=True, malicious_block_enabled=True)

    profiles = [
        ("vmess", ServerProfile(protocol="vmess", address="1.2.3.4", port=443, user_id="11111111-2222-3333-4444-555555555555", network="ws", tls="tls", sni="example.com")),
        ("vless_reality", ServerProfile(protocol="vless", address="1.2.3.4", port=443, user_id="11111111-2222-3333-4444-555555555555", flow="xtls-rprx-vision", tls="reality", sni="www.google.com", public_key="mH3bS4r8f6eG9qT1wX2yZ5aB7cD8eF0gH1iJ2kL3mNo", short_id="abcd", fingerprint="chrome")),
        ("mvless", ServerProfile(protocol="mvless", address="1.2.3.4", port=443, user_id="11111111-2222-3333-4444-555555555555", network="ws", tls="tls", sni="example.com")),
        ("trojan", ServerProfile(protocol="trojan", address="1.2.3.4", port=443, password="secret", tls="tls", sni="example.com")),
        ("shadowsocks", ServerProfile(protocol="shadowsocks", address="1.2.3.4", port=8388, security="aes-256-gcm", password="secret")),
        ("socks", ServerProfile(protocol="socks", address="127.0.0.1", port=1080)),
        ("wireguard_noise", ServerProfile(protocol="wireguard", address="162.159.192.1", port=2408, user_id=wg_priv, public_key=wg_pub, local_address="172.16.0.2/32", reserved="1,2,3", wnoise="quic", wnoisecount="15", wnoisedelay="1-2", wpayloadsize="5-10")),
        ("masque_h3", build_masque_profile(endpoint="162.159.198.1", port=443, transport="h3")),
        ("masque_h2", build_masque_profile(endpoint="162.159.198.1", port=443, transport="h2")),
        ("hysteria2", ServerProfile(protocol="hysteria2", address="1.2.3.4", port=8443, password="hy2pw", sni="example.com")),
        ("dnstt", ServerProfile(protocol="dnstt", address="8.8.8.8", port=53, public_key="0" * 64, extra={"dns_ip": "8.8.8.8", "dns_port": "53", "dns_domain": "t.example.com", "dns_pubkey": "0" * 64})),
        ("youtube_serverless", build_youtube_serverless_profile(isp="mci", socks_port=28108, http_port=28109)),
    ]

    for name, prof in profiles:
        cfg = build_xray_config(prof, settings, routing, warp=warp, enable_stats=False)
        _run_xray_test(xray, cfg, tmp_path, name)

    # Also validate Fragment + FakeHost + Mux + WARP Before + WARP After + Chain
    frag_settings = AppSettings(
        socks_port=28108,
        http_port=28109,
        fragment=FragmentSettings(mode=FragmentMode.TLS.value, packets="tlshello", length="10-20", interval="10-20", fake_host_enabled=True, fake_host="{rand}.cf.example.com", mux_enabled=True),
    )
    _run_xray_test(xray, build_xray_config(profiles[0][1], frag_settings, routing, enable_stats=False), tmp_path, "frag_mux_fakehost")

    warp_after_s = AppSettings(socks_port=28108, http_port=28109, fragment=FragmentSettings(warp_after=True))
    _run_xray_test(xray, build_xray_config(profiles[0][1], warp_after_s, routing, warp=warp, enable_stats=False), tmp_path, "warp_after")


@pytest.mark.skipif(_find_installed_xray() is None, reason="Mahsa Xray-core binary not installed locally")
def test_async_connect_and_disconnect_never_sticks(tmp_path):
    app = QApplication.instance() or QApplication([])
    st = StorageManager(tmp_path / "conn_test")
    st.settings.custom_xray_path = str(_find_installed_xray())
    st.settings.connection_mode = ConnectionMode.PROXY_ONLY.value
    st.settings.socks_port = 28208
    st.settings.http_port = 28209
    st.settings.speed_enabled = False
    st.save_settings()

    srv = st.add_server(
        ServerProfile(protocol="socks", remarks="LiveLocalTest", address="127.0.0.1", port=29999),
        select=True,
    )
    win = MainWindow(storage=st, enable_tray=False)
    try:
        win.connect_server_by_id(srv.id)
        deadline = time.monotonic() + 5.0
        while win._conn_state != ConnState.CONNECTED and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.05)
        assert win._conn_state == ConnState.CONNECTED
        assert win.core.is_running is True

        # Even if sys_proxy.disable() raises an exception, disconnect MUST still complete & reset UI!
        with patch.object(win.sys_proxy, "disable", side_effect=RuntimeError("simulated winreg error")):
            win.disconnect_core()
            deadline = time.monotonic() + 5.0
            while win._conn_state != ConnState.DISCONNECTED and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.05)

        assert win._conn_state == ConnState.DISCONNECTED
        assert win.core.is_running is False
        assert win.btn_connect.isEnabled() is True
    finally:
        win.disconnect_core(sync=True)
        win.close()


def test_sorting_multiselect_unlimited_free_and_crash_logger(tmp_path):
    app = QApplication.instance() or QApplication([])
    st = StorageManager(tmp_path / "sort_test")
    st.settings.confirm_remove = False
    st.save_settings()

    win = MainWindow(storage=st, enable_tray=False)
    try:
        for name, ms in [("Slow", 1200), ("Fast", 45), ("Dead", -1), ("New", 0), ("Mid", 250)]:
            st.add_server(ServerProfile(remarks=name, address="1.1.1.1", port=443, latency_ms=ms))
        win.refresh_server_list()

        # Sort Ping column ascending -> Fast (45), Mid (250), Slow (1200), New (0), Dead (-1)
        win.server_table.sortItems(4, Qt.SortOrder.AscendingOrder)
        ordered = [win.server_table.item(r, 1).text() for r in range(win.server_table.rowCount())]
        assert ordered == ["Fast", "Mid", "Slow", "New", "Dead"]

        # Ctrl+A multi-select
        win.select_all_servers()
        assert len(win.server_table.selected_server_ids()) == 5

        # Live FreeAndRotatingDialog signal updates MainWindow immediately while open
        dlg = FreeAndRotatingDialog(st, parent=win)
        dlg.configs_updated.connect(lambda _n: (win.refresh_tabs(), win.refresh_server_list()))
        assert dlg.sp_max.value() == 0  # Unlimited default!
        st.add_server(ServerProfile(remarks="LiveAdded", address="2.2.2.2", port=443))
        dlg.configs_updated.emit(1)
        assert win.server_table.rowCount() == 6
        dlg.close()

        # Unlimited fetch_free_configs(max_configs=0) returns all without cap
        fake_sub = "\n".join(f"trojan://pw{i}@1.1.1.{i%250+1}:443#N{i}" for i in range(120))
        class _Resp:
            ok = True
            text = fake_sub
        with patch("mahsa.services.free_configs.requests.get", return_value=_Resp()):
            fetched = fetch_free_configs(["https://example.invalid/sub.txt"], max_configs=0)
            assert len(fetched) == 120

        # Crash logger read/write/clear
        clear_crash_log(tmp_path)
        log_exception("unit_test", ValueError("boom_test"), data_dir=tmp_path)
        content = read_crash_log(tmp_path)
        assert "boom_test" in content

        # Rapid open & close dialog with active worker (must not crash)
        upd = UpdateCoreAndGfwDialog(st, win.core, win.assets_mgr, parent=win)
        upd.show()
        app.processEvents()
        upd.close()
        app.processEvents()
    finally:
        win.disconnect_core(sync=True)
        win.close()
