"""Tests for cross-platform System Proxy, TUN command builder, and Xray asset detection."""

from mahsa.core.system_net import SystemProxyManager, TunManager, get_lan_ips
from mahsa.core.xray_manager import detect_xray_asset_name, format_speed


def test_linux_proxy_command_generation():
    gnome_cmds = SystemProxyManager.build_linux_proxy_commands("GNOME", "127.0.0.1", 10809, "127.0.0.1", 10808, enable=True)
    assert any("org.gnome.system.proxy" in " ".join(c) and "manual" in c for c in gnome_cmds)
    assert any("10809" in c for c in gnome_cmds)

    gnome_off = SystemProxyManager.build_linux_proxy_commands("GNOME", "127.0.0.1", 0, "127.0.0.1", 0, enable=False)
    assert gnome_off[0][-1] == "none"

    kde_cmds = SystemProxyManager.build_linux_proxy_commands("KDE", "127.0.0.1", 10809, "127.0.0.1", 10808, enable=True)
    assert any("kioslaverc" in c and "http://127.0.0.1:10809" in c for c in kde_cmds)


def test_tun2socks_command_and_helpers():
    win_cmd = TunManager.build_tun2socks_command("tun2socks.exe", 10808, platform_name="win32")
    assert "wintun" in win_cmd and "socks5://127.0.0.1:10808" in win_cmd

    lin_cmd = TunManager.build_tun2socks_command("/usr/bin/tun2socks", 10808, platform_name="linux")
    assert "tun0" in lin_cmd

    assert detect_xray_asset_name().startswith("Xray-")
    assert detect_xray_asset_name().endswith(".zip")
    assert format_speed(512) == "512 B/s"
    assert "KB/s" in format_speed(4096)
    assert "MB/s" in format_speed(2 * 1024 * 1024)
    assert len(get_lan_ips()) >= 1
