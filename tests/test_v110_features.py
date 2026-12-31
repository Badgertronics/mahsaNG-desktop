"""Comprehensive tests for v1.1.0 features:
- 12,708-config virtualized table & O(1) storage performance
- Parallel multi-outbound batch_real_ping streaming & cancellation
- GitHub Auto-Updater SemVer & OS/arch asset selection
- Simplified Chinese (zh) localization, HelpBadge tooltips, ToggleSwitch, UpdateBanner, AppUpdateDialog
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from mahsa.i18n import HELP_TEXTS, TRANSLATIONS, is_rtl, tr, tr_help
from mahsa.models import ServerProfile
from mahsa.services.speedtest import batch_real_ping, batch_tcping
from mahsa.services.updater import UpdateInfo, is_newer_version, parse_semver, select_release_asset
from mahsa.storage import StorageManager
from mahsa.ui.dialogs.app_update_dialog import AppUpdateDialog
from mahsa.ui.main_window import MainWindow
from mahsa.ui.theme import get_stylesheet
from mahsa.ui.widgets.modern_controls import HelpBadge, ToggleSwitch, UpdateBanner
from mahsa.ui.widgets.server_list import ServerTableWidget


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_12708_configs_scale_and_live_cell_update(qapp, tmp_path: Path):
    """Ensure 12,708 configs load, lookup O(1), live-update cells, and sort with zero UI freeze."""
    storage = StorageManager(tmp_path)
    servers = [
        ServerProfile(
            protocol="vless" if i % 2 == 0 else "vmess",
            remarks=f"Server-{i:05d}",
            address=f"10.0.{(i // 256) % 256}.{i % 256}",
            port=443,
            password="11111111-1111-1111-1111-111111111111",
            latency_ms=-1,
        )
        for i in range(12708)
    ]
    storage.add_servers(servers)

    # 1. O(1) lookup for all 12,708 IDs
    all_ids = [s.id for s in servers]
    t0 = time.perf_counter()
    resolved = storage.get_servers_by_ids(all_ids)
    dt_lookup = time.perf_counter() - t0
    assert len(resolved) == 12708
    assert dt_lookup < 0.5, f"O(1) lookup took too long: {dt_lookup:.3f}s"

    # 2. Virtualized QTableView populate
    table = ServerTableWidget()
    t1 = time.perf_counter()
    table.populate(servers, selected_id=servers[0].id)
    dt_pop = time.perf_counter() - t1
    assert table.rowCount() == 12708
    assert dt_pop < 1.5, f"Virtualized table populate(12708) took too long: {dt_pop:.3f}s"

    # 3. Live single-cell updates (500 streaming ping results without rebuilding table)
    t2 = time.perf_counter()
    for i in range(500):
        table.update_server_latency(servers[i].id, 40 + i)
    dt_upd = time.perf_counter() - t2
    assert dt_upd < 0.5, f"500 live cell updates took too long: {dt_upd:.3f}s"
    assert table.item(0, 4).text() == "40 ms"
    assert table.item(499, 4).text() == "539 ms"

    # 4. Sort by Latency column
    t3 = time.perf_counter()
    table.sortItems(4, Qt.SortOrder.AscendingOrder)
    dt_sort = time.perf_counter() - t3
    assert dt_sort < 1.5, f"Sorting 12,708 rows took too long: {dt_sort:.3f}s"
    assert table.item(0, 4).text() == "40 ms"


def test_batch_tcping_streaming_and_cancel():
    servers = [
        ServerProfile(protocol="vless", remarks=f"S{i}", address="127.0.0.1", port=1)
        for i in range(12)
    ]
    seen: list[tuple[str, int, int, int]] = []
    cancel = threading.Event()

    def _on_each(srv: ServerProfile, ms: int, done: int, total: int):
        seen.append((srv.id, ms, done, total))
        if done >= 4:
            cancel.set()

    res = batch_tcping(servers, max_workers=4, cancel_event=cancel, result_cb=_on_each)
    assert len(seen) >= 4
    assert all(total == 12 for _, _, _, total in seen)
    assert isinstance(res, dict)


def test_batch_real_ping_cancellation_early(tmp_path: Path):
    storage = StorageManager(tmp_path)
    servers = [
        ServerProfile(protocol="vless", remarks=f"S{i}", address="127.0.0.1", port=443, password="11111111-1111-1111-1111-111111111111")
        for i in range(5)
    ]
    cancel = threading.Event()
    cancel.set()
    res = batch_real_ping(storage, Path("xray"), servers, cancel_event=cancel)
    assert res == {}


def test_updater_semver_and_asset_selection():
    assert parse_semver("v1.1.0") == (1, 1, 0)
    assert parse_semver("1.2.3-rc1") == (1, 2, 3)
    assert is_newer_version("1.1.0", "1.0.0") is True
    assert is_newer_version("v2.0.0", "1.9.9") is True
    assert is_newer_version("1.0.0", "1.0.0") is False
    assert is_newer_version("1.0.0", "1.1.0") is False

    assets = [
        {"name": "MahsaNG-Desktop-v1.1.0-windows-x86_64.zip", "browser_download_url": "https://example/win.zip", "size": 50_000_000},
        {"name": "mahsang-desktop_1.1.0_linux_amd64.deb", "browser_download_url": "https://example/amd64.deb", "size": 45_000_000},
        {"name": "MahsaNG-Desktop-v1.1.0-linux-amd64.tar.gz", "browser_download_url": "https://example/amd64.tar.gz", "size": 45_000_000},
        {"name": "MahsaNG-Desktop-v1.1.0-linux-arm64.tar.gz", "browser_download_url": "https://example/arm64.tar.gz", "size": 44_000_000},
    ]
    win = select_release_asset(assets, sys_name="Windows", machine="AMD64")
    assert win and win["name"].endswith("-windows-x86_64.zip")

    lin_arm = select_release_asset(assets, sys_name="Linux", machine="aarch64")
    assert lin_arm and "arm64" in lin_arm["name"]

    lin_x64 = select_release_asset(assets, sys_name="Linux", machine="x86_64")
    assert lin_x64 and "amd64" in lin_x64["name"]

    info = UpdateInfo(
        current_version="1.0.0",
        latest_version="1.1.0",
        tag_name="v1.1.0",
        release_name="v1.1.0",
        changelog="Big upgrade",
        html_url="https://github.com/Badgertronics/mahsaNG-desktop/releases/tag/v1.1.0",
        asset_name=win["name"],
        asset_url=win["browser_download_url"],
        asset_size=win["size"],
    )
    assert info.has_update is True


def test_chinese_i18n_and_help_texts():
    en_keys = set(TRANSLATIONS["en"].keys())
    assert en_keys.issubset(set(TRANSLATIONS["fa"].keys()))
    assert en_keys.issubset(set(TRANSLATIONS["zh"].keys()))
    assert tr("btn_connect", "zh") == "连接"
    assert tr("nav_free_configs", "zh") == "获取免费节点"
    assert is_rtl("fa") is True
    assert is_rtl("zh") is False
    assert is_rtl("en") is False

    help_keys = set(HELP_TEXTS["en"].keys())
    assert help_keys.issubset(set(HELP_TEXTS["fa"].keys()))
    assert help_keys.issubset(set(HELP_TEXTS["zh"].keys()))
    for lang in ("en", "fa", "zh"):
        assert len(tr_help("servers", lang)) > 20


def test_modern_ui_widgets_and_mainwindow_zh(qapp, tmp_path: Path):
    # Modern slim scrollbar theme check
    dark_qss = get_stylesheet("dark")
    light_qss = get_stylesheet("light")
    assert "QScrollBar::add-line" in dark_qss
    assert "QLabel#helpBadge" in dark_qss
    assert "QFrame#updateBanner" in light_qss

    storage = StorageManager(tmp_path)
    storage.settings.language = "zh"
    win = MainWindow(storage, enable_tray=False)
    try:
        assert win.windowTitle() == "MahsaNG 桌面版"
        assert isinstance(win.chk_ads_block, ToggleSwitch)
        assert isinstance(win.chk_malicious_block, ToggleSwitch)
        assert len(win._help_badges) >= 8
        for _k, badge in win._help_badges:
            assert isinstance(badge, HelpBadge)
            assert len(badge.toolTip()) > 10

        # Test UpdateBanner display
        win.update_banner.show_update("New v1.2.0 available!", "Update Now")
        assert win.update_banner.isHidden() is False

        # Test AppUpdateDialog instantiation with preloaded UpdateInfo
        info = UpdateInfo(
            current_version="1.1.0",
            latest_version="1.2.0",
            tag_name="v1.2.0",
            release_name="v1.2.0",
            changelog="### Changelog\n- Faster real ping",
            html_url="https://github.com/Badgertronics/mahsaNG-desktop/releases/tag/v1.2.0",
        )
        dlg = AppUpdateDialog(info, win)
        assert "1.2.0" in dlg.lbl_title.text()
        dlg.close()
    finally:
        win.quit_app()
