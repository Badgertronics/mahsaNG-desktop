"""Headless PySide6 UI smoke tests verifying MainWindow, RTL/LTR switching, and all dialogs."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from mahsa.constants import ProtocolType
from mahsa.models import FragmentSettings, PsiphonSettings, WarpProfile
from mahsa.storage import StorageManager
from mahsa.ui.dialogs.backup_dialog import BackupRestoreDialog
from mahsa.ui.dialogs.fragment_dialog import FragmentSettingsDialog
from mahsa.ui.dialogs.free_config_dialog import DonateConfigDialog, FreeAndRotatingDialog
from mahsa.ui.dialogs.info_dialogs import AboutAndHelpDialog, LogcatDialog, UpdateCoreAndGfwDialog
from mahsa.ui.dialogs.psiphon_dialog import PsiphonSettingsDialog
from mahsa.ui.dialogs.routing_dialog import GeoAssetsDialog, RoutingAndPerAppDialog
from mahsa.ui.dialogs.scanners_dialog import (
    CdnIpScannerDialog,
    DnsScannerDialog,
    NetworkToolsDialog,
    SpeedTestDialog,
    TelegramProxyDialog,
)
from mahsa.ui.dialogs.server_editor import ServerEditorDialog
from mahsa.ui.dialogs.settings_dialog import SettingsDialog
from mahsa.ui.dialogs.subscription_dialog import ConfigFilterDialog, SubscriptionManagerDialog
from mahsa.ui.dialogs.warp_dialog import MasqueDialog, WarpDialog
from mahsa.ui.dialogs.youtube_dialog import YouTubeConfigDialog
from mahsa.ui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_main_window_and_rtl_and_import(qapp, tmp_path):
    storage = StorageManager(tmp_path / "ui_test")
    win = MainWindow(storage=storage, enable_tray=False)
    try:
        count = win.import_uri_text(
            "vless://11111111-2222-3333-4444-555555555555@104.16.124.175:443?security=tls&type=ws#TestVLESS\n"
            "trojan://secret@example.com:443?security=tls#TestTrojan"
        )
        assert count == 2
        assert win.server_table.rowCount() == 2

        # Toggle Ads Block & Malicious Block switches
        win.chk_ads_block.setChecked(True)
        win.chk_malicious_block.setChecked(True)
        assert storage.routing.ads_block_enabled is True
        assert storage.routing.malicious_block_enabled is True

        # Switch to Persian (RTL) and Light theme
        storage.settings.language = "fa"
        storage.settings.theme = "light"
        win.apply_theme_and_language()
        assert qapp.layoutDirection() == Qt.LayoutDirection.RightToLeft

        # Switch back to English (LTR) and Dark theme
        storage.settings.language = "en"
        storage.settings.theme = "dark"
        win.apply_theme_and_language()
        assert qapp.layoutDirection() == Qt.LayoutDirection.LeftToRight
    finally:
        win.disconnect_core()
        win.close()


def test_all_dialogs_instantiate_cleanly(qapp, tmp_path):
    storage = StorageManager(tmp_path / "dialogs_test")
    win = MainWindow(storage=storage, enable_tray=False)
    try:
        dialogs = [
            ServerEditorDialog(protocol=ProtocolType.VMESS),
            ServerEditorDialog(protocol=ProtocolType.VLESS),
            ServerEditorDialog(protocol=ProtocolType.WIREGUARD),
            ServerEditorDialog(protocol=ProtocolType.HYSTERIA2),
            ServerEditorDialog(protocol=ProtocolType.MASQUE),
            ServerEditorDialog(protocol=ProtocolType.PSIPHON),
            ServerEditorDialog(protocol=ProtocolType.DNSTT),
            ServerEditorDialog(protocol=ProtocolType.CUSTOM),
            ServerEditorDialog(protocol=ProtocolType.CHAIN, all_servers=storage.servers),
            FragmentSettingsDialog(FragmentSettings()),
            WarpDialog(WarpProfile(), mode="add"),
            WarpDialog(WarpProfile(), mode="internal"),
            MasqueDialog(),
            YouTubeConfigDialog(),
            FreeAndRotatingDialog(storage),
            DonateConfigDialog(),
            CdnIpScannerDialog(),
            DnsScannerDialog(),
            TelegramProxyDialog(),
            NetworkToolsDialog(),
            SpeedTestDialog(10809),
            RoutingAndPerAppDialog(storage),
            GeoAssetsDialog(win.assets_mgr),
            SubscriptionManagerDialog(storage),
            ConfigFilterDialog(set(), False),
            PsiphonSettingsDialog(PsiphonSettings()),
            BackupRestoreDialog(storage),
            SettingsDialog(storage),
            LogcatDialog(win.core),
            UpdateCoreAndGfwDialog(storage, win.core, win.assets_mgr),
            AboutAndHelpDialog(win.assets_mgr),
        ]
        for dlg in dialogs:
            assert dlg.windowTitle()
            dlg.close()
    finally:
        win.disconnect_core()
        win.close()
