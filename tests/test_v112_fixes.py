"""Regression tests for v1.1.2 fixes:
1. Windows self-updater script (robocopy, recursive exe lookup, logging, WorkingDirectory, valid Popen flags)
2. Already-downloaded update cache verification & instant install without re-downloading
3. TUN/VPN PrivilegeRequiredError + Restart with Privileges helper & dialog detection
4. Per-option '?' HelpBadges across MainWindow sidebar and all configuration dialogs in en/fa/zh
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from mahsa.core.system_net import PrivilegeRequiredError, TunManager, restart_with_privileges
from mahsa.i18n import HELP_TEXTS, TRANSLATIONS, tr, tr_help
from mahsa.models import FragmentSettings, PsiphonSettings
from mahsa.services.updater import (
    UpdateInfo,
    build_windows_update_script,
    download_update_asset,
    find_cached_update_asset,
    verify_downloaded_asset,
)
from mahsa.storage import StorageManager
from mahsa.ui.dialogs.app_update_dialog import AppUpdateDialog
from mahsa.ui.dialogs.backup_dialog import BackupRestoreDialog
from mahsa.ui.dialogs.fragment_dialog import FragmentSettingsDialog
from mahsa.ui.dialogs.free_config_dialog import FreeAndRotatingDialog
from mahsa.ui.dialogs.psiphon_dialog import PsiphonSettingsDialog
from mahsa.ui.dialogs.routing_dialog import RoutingAndPerAppDialog
from mahsa.ui.dialogs.settings_dialog import SettingsDialog
from mahsa.ui.dialogs.youtube_dialog import YouTubeConfigDialog
from mahsa.ui.main_window import MainWindow
from mahsa.ui.widgets.modern_controls import HelpBadge


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_cached_update_verification_and_skip_redownload(qapp, tmp_path: Path):
    zip_name = "MahsaNG-Desktop-v1.1.2-windows-x86_64.zip"
    zip_path = tmp_path / zip_name
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("MahsaNG-Desktop.exe", b"MZ-fake-exe")
        zf.writestr("_internal/test.dll", b"dll")

    valid_size = zip_path.stat().st_size
    assert verify_downloaded_asset(zip_path, expected_size=valid_size) is True
    assert verify_downloaded_asset(zip_path, expected_size=valid_size + 10) is False

    # Corrupted zip must fail verification
    bad_zip = tmp_path / "corrupt.zip"
    bad_zip.write_bytes(b"not a zip file")
    assert verify_downloaded_asset(bad_zip) is False

    info = UpdateInfo(
        current_version="1.1.0",
        latest_version="1.1.2",
        tag_name="v1.1.2",
        release_name="v1.1.2",
        changelog="Fixes",
        html_url="https://github.com/Badgertronics/mahsaNG-desktop/releases/tag/v1.1.2",
        asset_name=zip_name,
        asset_url="https://example.invalid/should-not-be-fetched.zip",
        asset_size=valid_size,
    )
    cached = find_cached_update_asset(info, dest_dir=tmp_path)
    assert cached == zip_path

    # download_update_asset must return cached file WITHOUT making any network request!
    result_path = download_update_asset(info, dest_dir=tmp_path)
    assert result_path == zip_path

    # AppUpdateDialog must show "Install Downloaded Update" when cached zip exists
    with patch("mahsa.ui.dialogs.app_update_dialog.find_cached_update_asset", return_value=zip_path):
        dlg = AppUpdateDialog(info)
        try:
            assert "Install Downloaded Update" in dlg.btn_download.text()
            assert dlg.btn_download.isEnabled() is True
            assert "Already downloaded" in dlg.lbl_status.text()
        finally:
            dlg.close()


def test_windows_self_update_script_uses_robocopy_and_logging(tmp_path: Path):
    script = build_windows_update_script(
        zip_path=tmp_path / "update.zip",
        target_dir=tmp_path / "app",
        exe_name="MahsaNG-Desktop.exe",
        pid=12345,
        log_path=tmp_path / "update.log",
    )
    assert "robocopy" in script
    assert "mahsang_self_update" in script or "update.log" in script
    assert "-WorkingDirectory $targetDir" in script
    assert "Get-ChildItem -Path $stageDir -Filter $exeName -Recurse" in script
    assert "Copy-Item" not in script


def test_tun_privilege_error_and_restart_helper(tmp_path: Path):
    tun = TunManager(tmp_path)
    with patch.object(tun, "is_admin", return_value=False):
        with pytest.raises(PrivilegeRequiredError) as exc_info:
            tun.start(10808)
    assert MainWindow._is_privilege_error(str(exc_info.value)) is True
    assert MainWindow._is_privilege_error("Some other error") is False
    assert callable(restart_with_privileges)


def test_per_option_help_badges_everywhere(qapp, tmp_path: Path):
    # All new UI strings and opt_* help texts exist in en, fa, zh
    for key in ("btn_restart_admin", "btn_switch_sys_proxy", "btn_install_now", "update_banner_cached_msg"):
        for lang in ("en", "fa", "zh"):
            assert key in TRANSLATIONS[lang]
            assert len(tr(key, lang)) > 0

    opt_keys = [k for k in HELP_TEXTS["en"] if k.startswith("opt_")]
    assert len(opt_keys) >= 50
    for k in opt_keys:
        for lang in ("en", "fa", "zh"):
            assert len(tr_help(k, lang)) > 10

    storage = StorageManager(tmp_path)
    win = MainWindow(storage, enable_tray=False)
    try:
        # Sidebar alone has 23 option badges + 5 section badges + toolbar/tabs/dock badges
        assert len(win._help_badges) >= 30

        # Check per-option HelpBadges inside key dialogs
        for dlg in (
            SettingsDialog(storage, win),
            FragmentSettingsDialog(FragmentSettings(), parent=win),
            FreeAndRotatingDialog(storage, parent=win),
            YouTubeConfigDialog(parent=win),
            RoutingAndPerAppDialog(storage, win),
            PsiphonSettingsDialog(PsiphonSettings(), win),
            BackupRestoreDialog(storage, win),
        ):
            badges = dlg.findChildren(HelpBadge)
            assert len(badges) >= 3, f"{type(dlg).__name__} should have multiple per-option HelpBadges"
            dlg.close()
    finally:
        win.quit_app()
