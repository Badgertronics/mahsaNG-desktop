"""Regression tests for v1.1.1 fixes:
1. Port-in-use fallback (127.0.0.1:10808 occupied -> automatic free port selection for YouTube ServerLess & VLESS)
2. Large QR code compaction & crisp rendering in QRShareDialog
3. Server list sorting preservation across set_active_server() and populate()
4. Centered '+' icon button (addIconBtn), unified speedPill, transparent QLabel QSS, hidden empty rotating badge
5. Complete '?' HelpBadges across all dialogs in en/fa/zh
"""

from __future__ import annotations

import os
import socket
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from mahsa.core.xray_manager import CoreManager, _is_port_free, _pick_available_port
from mahsa.i18n import HELP_TEXTS, tr_help
from mahsa.models import ServerProfile
from mahsa.parsers.uri_parser import export_uri
from mahsa.services.qr_utils import compact_qr_payload, generate_qr_png_bytes
from mahsa.services.youtube_service import build_youtube_serverless_profile
from mahsa.storage import StorageManager
from mahsa.ui.main_window import MainWindow
from mahsa.ui.theme import get_stylesheet
from mahsa.ui.widgets.modern_controls import HelpBadge
from mahsa.ui.widgets.qr_dialog import QRShareDialog
from mahsa.ui.widgets.server_list import ServerTableWidget


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_port_in_use_detection_and_fallback(tmp_path: Path):
    """When preferred port is occupied by another listener, CoreManager picks a free port and starts cleanly."""
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    occupied_port = blocker.getsockname()[1]
    try:
        assert _is_port_free("127.0.0.1", occupied_port) is False
        picked = _pick_available_port("127.0.0.1", occupied_port, set())
        assert picked != occupied_port
        assert _is_port_free("127.0.0.1", picked) is True

        # End-to-end check with real Xray binary if present on host
        storage = StorageManager(tmp_path)
        storage.settings.socks_port = occupied_port
        storage.settings.http_port = occupied_port
        storage.save_settings()
        core = CoreManager(storage)
        # Check system/user xray binary if available
        default_user_xray = Path(os.environ.get("APPDATA", "")) / "MahsaNG-Desktop" / "bin" / "xray.exe"
        if not core.get_xray_binary() and default_user_xray.is_file():
            storage.settings.custom_xray_path = str(default_user_xray)
        if core.get_xray_binary():
            yt_prof = build_youtube_serverless_profile(socks_port=occupied_port, http_port=occupied_port)
            try:
                core.start(yt_prof)
                assert core.is_running is True
                assert core.active_socks_port != occupied_port
                assert core.active_http_port != occupied_port
                assert core.active_socks_port != core.active_http_port
                assert (storage.runtime_dir / "active_core.pid").is_file()
            finally:
                core.stop()
                assert not (storage.runtime_dir / "active_core.pid").exists()
    finally:
        blocker.close()


def test_large_youtube_serverless_qr_compaction_and_dialog(qapp):
    yt_prof = build_youtube_serverless_profile()
    raw_uri = export_uri(yt_prof)
    compact = compact_qr_payload(raw_uri)
    assert len(compact) < len(raw_uri) * 0.85, "JSON QR payload should be minified significantly"

    png = generate_qr_png_bytes(raw_uri)
    assert png.startswith(b"\x89PNG")

    # Oversized payload (>2953 bytes) should raise clear ValueError
    with pytest.raises(ValueError, match="too large"):
        generate_qr_png_bytes("A" * 3500)

    dlg = QRShareDialog(yt_prof.remarks, raw_uri)
    try:
        assert dlg._qr_pixmap is not None and not dlg._qr_pixmap.isNull()
        assert dlg.qr_label.pixmap() is not None and not dlg.qr_label.pixmap().isNull()
        assert dlg.qr_label.pixmap().width() >= 380
        badges = dlg.findChildren(HelpBadge)
        assert len(badges) >= 1
    finally:
        dlg.close()


def test_server_table_preserves_sort_on_connect_and_populate(qapp):
    table = ServerTableWidget()
    servers = [
        ServerProfile(protocol="vless", remarks="Slow", address="1.1.1.1", port=443, latency_ms=420),
        ServerProfile(protocol="vless", remarks="Fast", address="1.1.1.2", port=443, latency_ms=55),
        ServerProfile(protocol="vless", remarks="Medium", address="1.1.1.3", port=443, latency_ms=180),
    ]
    table.populate(servers)
    table.sortItems(4, Qt.SortOrder.AscendingOrder)
    assert [table.item(r, 1).text() for r in range(3)] == ["Fast", "Medium", "Slow"]

    # Calling set_active_server must NOT lose sort order
    table.set_active_server(servers[1].id)
    assert table.item(0, 1).text().endswith("Fast")
    assert table.item(1, 1).text() == "Medium"
    assert table.item(2, 1).text() == "Slow"

    # Calling populate() again must ALSO preserve the active sort column/order!
    table.populate(servers, active_id=servers[1].id)
    assert table.item(0, 1).text().endswith("Fast")
    assert table.item(1, 1).text() == "Medium"
    assert table.item(2, 1).text() == "Slow"


def test_ui_polish_centered_add_button_and_speed_pill(qapp, tmp_path: Path):
    for theme in ("dark", "light"):
        qss = get_stylesheet(theme)
        assert "QLabel, QCheckBox, QRadioButton" in qss
        assert "QLabel#speedPill" in qss
        assert "QPushButton#addIconBtn::menu-indicator" in qss

    storage = StorageManager(tmp_path)
    win = MainWindow(storage, enable_tray=False)
    try:
        assert win.btn_add.objectName() == "addIconBtn"
        assert win.btn_tools.objectName() == "iconBtn"
        assert win.lbl_speed.objectName() == "speedPill"
        assert win.btn_test_status.objectName() == "statusBtn"
        assert win.lbl_rot_badge.isHidden() is True
    finally:
        win.quit_app()


def test_all_help_texts_present_in_en_fa_zh():
    en_keys = set(HELP_TEXTS["en"].keys())
    assert len(en_keys) >= 30
    assert en_keys.issubset(set(HELP_TEXTS["fa"].keys()))
    assert en_keys.issubset(set(HELP_TEXTS["zh"].keys()))
    for k in en_keys:
        for lang in ("en", "fa", "zh"):
            assert len(tr_help(k, lang)) > 15
