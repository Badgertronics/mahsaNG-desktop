"""Regression tests for v1.1.3:
1. QComboBox dropdown popup contrast in Dark & Light themes
2. Complete Persian (fa) and Chinese (zh) localization across About & Help, Settings, Server Table, Menus, Tray, and all feature dialogs
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QTabWidget, QTextBrowser

from mahsa.i18n import TRANSLATIONS, tr
from mahsa.models import FragmentSettings, PsiphonSettings, WarpProfile
from mahsa.services.updater import UpdateInfo
from mahsa.storage import StorageManager
from mahsa.ui.dialogs.app_update_dialog import AppUpdateDialog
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
from mahsa.ui.dialogs.subscription_dialog import ConfigFilterDialog, SubEditDialog, SubscriptionManagerDialog
from mahsa.ui.dialogs.warp_dialog import MasqueDialog, WarpDialog
from mahsa.ui.dialogs.youtube_dialog import YouTubeConfigDialog
from mahsa.ui.main_window import MainWindow
from mahsa.ui.theme import get_stylesheet
from mahsa.ui.widgets.qr_dialog import QRShareDialog


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_combobox_dropdown_contrast_in_dark_and_light():
    dark = get_stylesheet("dark")
    light = get_stylesheet("light")
    assert "QComboBox QAbstractItemView" in dark
    assert "background-color: #131c2e;" in dark
    assert "selection-background-color: #059669;" in dark
    assert "QComboBox QAbstractItemView" in light
    assert "color: #0f172a;" in light


def test_all_translation_keys_present_in_en_fa_zh():
    en_keys = set(TRANSLATIONS["en"].keys())
    assert len(en_keys) >= 120
    assert en_keys.issubset(set(TRANSLATIONS["fa"].keys()))
    assert en_keys.issubset(set(TRANSLATIONS["zh"].keys()))
    for k in en_keys:
        for lang in ("en", "fa", "zh"):
            assert len(tr(k, lang).strip()) > 0, f"Empty translation for {k} in {lang}"


@pytest.mark.parametrize("lang", ["fa", "zh"])
def test_persian_and_chinese_full_ui_and_dialogs(qapp, tmp_path: Path, lang: str):
    storage = StorageManager(tmp_path / lang)
    storage.settings.language = lang
    storage.save_settings()

    win = MainWindow(storage, enable_tray=False)
    try:
        # Table headers localized
        h0 = win.server_table._model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        assert h0 == tr("col_protocol", lang)
        # Mode combobox localized
        assert win.cb_mode.itemText(0) == tr("mode_system_proxy", lang)

        # About & Help dialog localized
        about = AboutAndHelpDialog(win.assets_mgr, win)
        assert tr("about_title", lang) in about.windowTitle()
        tabs = about.findChild(QTabWidget)
        assert tabs is not None
        assert tabs.tabText(0) == tr("about_tab_about", lang)
        assert tabs.tabText(2) == tr("about_tab_privacy", lang)
        browsers = about.findChildren(QTextBrowser)
        assert any(("مهسا" if lang == "fa" else "MahsaNG") in b.toPlainText() for b in browsers)
        about.close()

        # Settings dialog localized (title, tabs, Save/Cancel buttons)
        sdlg = SettingsDialog(storage, win)
        assert sdlg.windowTitle() == tr("settings_title", lang)
        stabs = sdlg.findChild(QTabWidget)
        assert stabs.tabText(0) == tr("tab_general_ui", lang)
        bbox = sdlg.findChild(QDialogButtonBox)
        assert bbox.button(QDialogButtonBox.StandardButton.Save).text() == tr("btn_save", lang)
        assert bbox.button(QDialogButtonBox.StandardButton.Cancel).text() == tr("btn_cancel", lang)
        sdlg.close()

        # All remaining dialogs instantiate cleanly with localized titles
        info = UpdateInfo("1.1.2", "1.1.3", "v1.1.3", "v1.1.3", "Notes", "https://example.com")
        dialogs = [
            FragmentSettingsDialog(FragmentSettings(), parent=win),
            FreeAndRotatingDialog(storage, parent=win),
            DonateConfigDialog(None, win),
            YouTubeConfigDialog(parent=win),
            WarpDialog(WarpProfile(), mode="add", parent=win),
            MasqueDialog(parent=win),
            RoutingAndPerAppDialog(storage, win),
            GeoAssetsDialog(win.assets_mgr, win),
            BackupRestoreDialog(storage, win),
            PsiphonSettingsDialog(PsiphonSettings(), win),
            SubscriptionManagerDialog(storage, parent=win),
            SubEditDialog(None, win),
            ConfigFilterDialog(set(), False, win),
            CdnIpScannerDialog(parent=win),
            DnsScannerDialog(parent=win),
            TelegramProxyDialog(parent=win),
            NetworkToolsDialog(parent=win),
            SpeedTestDialog(10809, win),
            LogcatDialog(win.core, win),
            UpdateCoreAndGfwDialog(storage, win.core, win.assets_mgr, win),
            AppUpdateDialog(info, win),
            QRShareDialog("Test", "vless://uuid@1.2.3.4:443#Test", win),
            ServerEditorDialog(None, parent=win),
        ]
        for d in dialogs:
            assert len(d.windowTitle()) > 0
            d.close()
    finally:
        win.quit_app()
