"""Main Window for MahsaNG Desktop — full feature parity with MahsaNG Android."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import requests
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from mahsa import __app_name__, __version__
from mahsa.constants import ConnectionMode, ProtocolType
from mahsa.core.assets_manager import AssetsManager
from mahsa.core.system_net import SystemProxyManager, TunManager
from mahsa.core.xray_manager import CoreManager, TrafficStats, format_speed
from mahsa.i18n import is_rtl, tr
from mahsa.models import FragmentSettings, ServerProfile, new_id
from mahsa.parsers.uri_parser import export_batch, export_uri, parse_batch, parse_uri
from mahsa.services.free_configs import RotatingConfigEngine
from mahsa.services.qr_utils import decode_qr_from_image
from mahsa.services.speedtest import batch_tcping, real_ping_profile, tcping, test_http_delay
from mahsa.services.subscriptions import update_all_subscriptions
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
from mahsa.ui.theme import get_stylesheet
from mahsa.ui.tray import MahsaTrayIcon
from mahsa.ui.widgets.qr_dialog import QRShareDialog
from mahsa.ui.widgets.server_list import ServerTableWidget
from mahsa.ui.workers import FunctionWorker


class MainWindow(QMainWindow):
    stats_updated = Signal(object)
    rotate_requested = Signal(object)

    def __init__(self, storage: StorageManager | None = None, *, enable_tray: bool = True) -> None:
        super().__init__()
        self.storage = storage or StorageManager()
        self.assets_mgr = AssetsManager(self.storage.assets_dir)
        self.assets_mgr.copy_bundled_rules()

        self.core = CoreManager(self.storage)
        self.sys_proxy = SystemProxyManager()
        self.tun_mgr = TunManager(self.storage.bin_dir)
        self.rotator = RotatingConfigEngine(
            self.storage,
            check_health_fn=lambda: test_http_delay(self.storage.settings.http_port, timeout=6.0),
            switch_server_fn=lambda srv: self.rotate_requested.emit(srv),
            log_fn=self.core.emit_log,
        )

        self._active_workers: list[FunctionWorker] = []
        self._filter_protocols: set[str] = set()
        self._filter_only_ok: bool = False
        self._active_sub_filter: str | None = None  # None = All, "" = Default, else sub_id
        self._force_quit = False
        self.tray: MahsaTrayIcon | None = None

        icon_path = Path(__file__).resolve().parents[2] / "assets" / "icon.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.resize(1160, 740)
        self.stats_updated.connect(self._on_stats_ui)
        self.rotate_requested.connect(self._on_rotate_server)
        self.core.add_stats_listener(lambda st: self.stats_updated.emit(st))

        self._build_ui()
        self.apply_theme_and_language()
        self.refresh_tabs()
        self.refresh_server_list()

        if enable_tray and MahsaTrayIcon.isSystemTrayAvailable():
            self.tray = MahsaTrayIcon(self, icon_path if icon_path.exists() else None)
            self.tray.show()

        if self.storage.settings.auto_connect_on_start and self.storage.get_selected_server():
            self.connect_selected()

    # ---- UI Construction ----

    def _t(self, key: str) -> str:
        return tr(key, self.storage.settings.language)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Left Sidebar (MahsaNG Drawer) ----
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(235)
        side_outer = QVBoxLayout(self.sidebar)
        side_outer.setContentsMargins(8, 12, 8, 10)
        side_outer.setSpacing(4)

        self.lbl_brand = QLabel(f"🛡️ {__app_name__}\nv{__version__}")
        self.lbl_brand.setStyleSheet("font-size: 15px; font-weight: 700; color: #34d399; padding: 6px 8px;")
        side_outer.addWidget(self.lbl_brand)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_container = QWidget()
        self.nav_layout = QVBoxLayout(nav_container)
        self.nav_layout.setContentsMargins(0, 0, 0, 0)
        self.nav_layout.setSpacing(3)
        scroll.setWidget(nav_container)
        side_outer.addWidget(scroll, 1)

        # Inline toggles: Ads Block & Malicious Block (matching menu_drawer.xml)
        self.chk_ads_block = QCheckBox(self._t("nav_ads_block"))
        self.chk_ads_block.setChecked(self.storage.routing.ads_block_enabled)
        self.chk_ads_block.toggled.connect(self._on_ads_toggled)
        self.nav_layout.addWidget(self.chk_ads_block)

        self.chk_malicious_block = QCheckBox(self._t("nav_malicious_block"))
        self.chk_malicious_block.setChecked(self.storage.routing.malicious_block_enabled)
        self.chk_malicious_block.toggled.connect(self._on_malicious_toggled)
        self.nav_layout.addWidget(self.chk_malicious_block)

        self._nav_buttons: list[tuple[str, QPushButton]] = []
        nav_items = [
            ("nav_free_configs", self.open_free_configs_dialog),
            ("nav_warp_generate", lambda: self.open_warp_dialog("add")),
            ("nav_warp_setup", lambda: self.open_warp_dialog("internal")),
            ("nav_masque", self.open_masque_dialog),
            ("nav_youtube", self.open_youtube_dialog),
            ("nav_telegram_proxy", self.open_telegram_proxy_dialog),
            ("nav_donate", self.open_donate_dialog),
            ("nav_tunnel", lambda: self.open_server_editor(protocol=ProtocolType.CHAIN)),
            ("nav_dns_scanner", self.open_dns_scanner_dialog),
            ("nav_ip_scanner", self.open_ip_scanner_dialog),
            ("nav_network_tools", self.open_network_tools_dialog),
            ("nav_psiphon", self.open_psiphon_dialog),
            ("nav_subscriptions", self.open_subscriptions_dialog),
            ("nav_routing", self.open_routing_dialog),
            ("nav_geo_assets", self.open_geo_assets_dialog),
            ("nav_backup", self.open_backup_dialog),
            ("nav_update", self.open_update_dialog),
            ("nav_settings", self.open_settings_dialog),
            ("nav_logcat", self.open_logcat_dialog),
            ("nav_about", self.open_about_dialog),
        ]
        for key, handler in nav_items:
            btn = QPushButton(self._t(key))
            btn.setObjectName("navBtn")
            btn.clicked.connect(handler)
            self.nav_layout.addWidget(btn)
            self._nav_buttons.append((key, btn))
        self.nav_layout.addStretch(1)

        outer.addWidget(self.sidebar)

        # ---- Right Main Area ----
        right_w = QWidget()
        right_l = QVBoxLayout(right_w)
        right_l.setContentsMargins(0, 0, 0, 0)
        right_l.setSpacing(0)
        outer.addWidget(right_w, 1)

        # Top Toolbar
        toolbar = QFrame()
        toolbar.setObjectName("toolbarBar")
        tb_l = QHBoxLayout(toolbar)
        tb_l.setContentsMargins(12, 8, 12, 8)
        tb_l.setSpacing(8)

        self.btn_add = QPushButton(self._t("btn_add"))
        self.btn_add.setObjectName("primaryBtn")
        self.btn_add.setMenu(self._build_add_menu())

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(self._t("search_placeholder"))
        self.ed_search.textChanged.connect(lambda _: self.refresh_server_list())

        self.btn_filter = QPushButton(self._t("btn_filter"))
        self.btn_filter.clicked.connect(self.open_filter_dialog)

        self.btn_fragment = QPushButton(self._t("btn_fragment"))
        self.btn_fragment.clicked.connect(self.open_global_fragment_dialog)

        self.cb_mode = QComboBox()
        self.cb_mode.addItem(self._t("mode_system_proxy"), ConnectionMode.SYSTEM_PROXY.value)
        self.cb_mode.addItem(self._t("mode_tun_vpn"), ConnectionMode.TUN_VPN.value)
        self.cb_mode.addItem(self._t("mode_proxy_only"), ConnectionMode.PROXY_ONLY.value)
        midx = self.cb_mode.findData(self.storage.settings.connection_mode)
        if midx >= 0:
            self.cb_mode.setCurrentIndex(midx)
        self.cb_mode.currentIndexChanged.connect(self._on_mode_changed)

        self.btn_tools = QPushButton(self._t("btn_tools"))
        self.btn_tools.setMenu(self._build_tools_menu())

        tb_l.addWidget(self.btn_add)
        tb_l.addWidget(self.ed_search, 1)
        tb_l.addWidget(self.btn_filter)
        tb_l.addWidget(self.btn_fragment)
        tb_l.addWidget(self.cb_mode)
        tb_l.addWidget(self.btn_tools)
        right_l.addWidget(toolbar)

        # Subscription Group Tabs
        self.sub_tabs = QTabBar()
        self.sub_tabs.setExpanding(False)
        self.sub_tabs.currentChanged.connect(self._on_sub_tab_changed)
        right_l.addWidget(self.sub_tabs)

        # Server Table
        content_wrap = QWidget()
        cw_l = QVBoxLayout(content_wrap)
        cw_l.setContentsMargins(12, 8, 12, 8)
        self.server_table = ServerTableWidget()
        self.server_table.server_selected.connect(self._on_server_selected)
        self.server_table.server_connect_requested.connect(self.connect_server_by_id)
        self.server_table.server_edit_requested.connect(self.edit_server_by_id)
        self.server_table.server_share_requested.connect(self.share_server_by_id)
        self.server_table.server_duplicate_requested.connect(self.duplicate_server_by_id)
        self.server_table.server_tcping_requested.connect(self.tcping_server_by_id)
        self.server_table.server_realping_requested.connect(self.realping_server_by_id)
        self.server_table.server_fragment_requested.connect(self.fragment_override_by_id)
        self.server_table.server_delete_requested.connect(self.delete_server_by_id)
        self.server_table.order_changed.connect(self._on_reorder)
        cw_l.addWidget(self.server_table, 1)
        right_l.addWidget(content_wrap, 1)

        # Bottom Status Bar + Connect Button
        status_bar = QFrame()
        status_bar.setObjectName("statusBarFrame")
        sb_l = QHBoxLayout(status_bar)
        sb_l.setContentsMargins(14, 10, 14, 10)
        sb_l.setSpacing(12)

        self.btn_test_status = QPushButton(self._t("status_disconnected"))
        self.btn_test_status.setFlat(True)
        self.btn_test_status.clicked.connect(self.test_active_connection)

        self.lbl_speed = QLabel("↑ 0 B/s  ↓ 0 B/s")
        self.lbl_speed.setStyleSheet("color: #94a3b8; font-weight: 600;")

        self.lbl_rot_badge = QLabel("")
        self.lbl_rot_badge.setStyleSheet("color: #34d399; font-weight: 600;")

        self.btn_connect = QPushButton(self._t("btn_connect"))
        self.btn_connect.setObjectName("connectBtn")
        self.btn_connect.setProperty("connected", "false")
        self.btn_connect.clicked.connect(self.toggle_connection)

        sb_l.addWidget(self.btn_test_status, 1)
        sb_l.addWidget(self.lbl_rot_badge)
        sb_l.addWidget(self.lbl_speed)
        sb_l.addWidget(self.btn_connect)
        right_l.addWidget(status_bar)

    def _build_add_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(self._t("menu_import_clipboard"), self.import_from_clipboard)
        menu.addAction(self._t("menu_import_qr"), self.import_from_qr_image)
        menu.addSeparator()
        for proto in (
            ProtocolType.VMESS,
            ProtocolType.VLESS,
            ProtocolType.MVLESS,
            ProtocolType.TROJAN,
            ProtocolType.SHADOWSOCKS,
            ProtocolType.SOCKS,
            ProtocolType.WIREGUARD,
            ProtocolType.HYSTERIA2,
            ProtocolType.MASQUE,
            ProtocolType.PSIPHON,
            ProtocolType.DNSTT,
            ProtocolType.MASTERDNS,
            ProtocolType.FLOWDRIVER,
            ProtocolType.GOOSERELAY,
            ProtocolType.SKIRK,
            ProtocolType.CHAIN,
        ):
            menu.addAction(f"Add {proto.label}", lambda p=proto: self.open_server_editor(protocol=p))
        menu.addSeparator()
        menu.addAction(self._t("menu_import_custom_clipboard"), self.import_custom_json_clipboard)
        menu.addAction(self._t("menu_import_custom_file"), self.import_custom_json_file)
        menu.addAction(self._t("menu_import_custom_url"), self.import_custom_json_url)
        return menu

    def _build_tools_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(self._t("menu_update_subs"), self.update_all_subs)
        menu.addAction(self._t("menu_ping_all"), self.tcping_all_servers)
        menu.addAction(self._t("menu_real_ping_all"), self.realping_all_servers)
        menu.addAction(self._t("menu_sort_results"), self.sort_by_results)
        menu.addAction(self._t("menu_speed_test"), self.open_speed_test_dialog)
        menu.addSeparator()
        menu.addAction(self._t("menu_del_dup"), self.remove_duplicates)
        menu.addAction(self._t("menu_del_invalid"), self.remove_invalid)
        menu.addAction(self._t("menu_del_all"), self.remove_all_servers)
        menu.addSeparator()
        menu.addAction(self._t("menu_export_all"), self.export_all_to_clipboard)
        menu.addAction(self._t("menu_restart_service"), self.restart_connection)
        return menu

    # ---- Theme & Language ----

    def apply_theme_and_language(self) -> None:
        lang = self.storage.settings.language
        theme = self.storage.settings.theme
        app = QApplication.instance()
        if app:
            app.setStyleSheet(get_stylesheet(theme))
            app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if is_rtl(lang) else Qt.LayoutDirection.LeftToRight)
        self.setWindowTitle(self._t("app_title"))
        self.chk_ads_block.setText(self._t("nav_ads_block"))
        self.chk_malicious_block.setText(self._t("nav_malicious_block"))
        for key, btn in self._nav_buttons:
            btn.setText(self._t(key))
        self.btn_add.setText(self._t("btn_add"))
        self.ed_search.setPlaceholderText(self._t("search_placeholder"))
        self.btn_filter.setText(self._t("btn_filter"))
        self.btn_fragment.setText(self._t("btn_fragment"))
        self.btn_tools.setText(self._t("btn_tools"))
        self._update_connection_ui()

    # ---- Helpers ----

    def _run_worker(self, fn, on_ok=None, on_err=None) -> FunctionWorker:
        w = FunctionWorker(fn)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)

        if on_ok:
            w.finished_result.connect(on_ok)
        if on_err:
            w.failed.connect(on_err)
        w.finished.connect(_cleanup)
        w.start()
        return w

    def refresh_tabs(self) -> None:
        self.sub_tabs.blockSignals(True)
        while self.sub_tabs.count() > 0:
            self.sub_tabs.removeTab(0)
        self.sub_tabs.addTab(self._t("tab_all"))
        self.sub_tabs.setTabData(0, None)
        self.sub_tabs.addTab(self._t("tab_default"))
        self.sub_tabs.setTabData(1, "")
        for sub in self.storage.subscriptions:
            idx = self.sub_tabs.addTab(sub.remarks)
            self.sub_tabs.setTabData(idx, sub.id)
        self.sub_tabs.setCurrentIndex(0)
        self._active_sub_filter = None
        self.sub_tabs.blockSignals(False)

    def _on_sub_tab_changed(self, idx: int) -> None:
        self._active_sub_filter = self.sub_tabs.tabData(idx)
        self.refresh_server_list()

    def refresh_server_list(self) -> None:
        servers = self.storage.filter_servers(
            query=self.ed_search.text(),
            subscription_id=self._active_sub_filter,
            protocols=self._filter_protocols or None,
            only_tested_ok=self._filter_only_ok,
        )
        active_id = self.core.current_profile.id if self.core.is_running and self.core.current_profile else ""
        self.server_table.populate(servers, selected_id=self.storage.settings.selected_server_id, active_id=active_id)
        rot = self.storage.settings.rotating
        self.lbl_rot_badge.setText("🔄 Rotating ON" if rot.enabled else "")

    def _on_server_selected(self, server_id: str) -> None:
        self.storage.set_selected_server(server_id)

    def _on_reorder(self, from_idx: int, to_idx: int) -> None:
        self.storage.reorder_server(from_idx, to_idx)
        self.refresh_server_list()

    def _on_ads_toggled(self, checked: bool) -> None:
        self.storage.routing.ads_block_enabled = checked
        self.storage.save_routing()
        if self.core.is_running:
            self.restart_connection()

    def _on_malicious_toggled(self, checked: bool) -> None:
        self.storage.routing.malicious_block_enabled = checked
        self.storage.save_routing()
        if self.core.is_running:
            self.restart_connection()

    def _on_mode_changed(self) -> None:
        mode = str(self.cb_mode.currentData())
        self.set_connection_mode(mode)

    def set_connection_mode(self, mode: str) -> None:
        self.storage.settings.connection_mode = mode
        self.storage.save_settings()
        idx = self.cb_mode.findData(mode)
        if idx >= 0 and self.cb_mode.currentIndex() != idx:
            self.cb_mode.blockSignals(True)
            self.cb_mode.setCurrentIndex(idx)
            self.cb_mode.blockSignals(False)
        if self.core.is_running:
            self.restart_connection()

    # ---- Connection Lifecycle ----

    def toggle_connection(self) -> None:
        if self.core.is_running:
            self.disconnect_core()
        else:
            self.connect_selected()

    def connect_selected(self) -> None:
        srv = self.storage.get_selected_server()
        if not srv:
            QMessageBox.information(self, "No Server", "Add or import a server config first.")
            return
        self.connect_server_by_id(srv.id)

    def connect_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if not srv:
            return
        self.storage.set_selected_server(srv.id)
        self.disconnect_core()
        try:
            self.core.start(srv)
            mode = self.storage.settings.connection_mode
            if mode == ConnectionMode.SYSTEM_PROXY.value:
                self.sys_proxy.enable("127.0.0.1", self.storage.settings.http_port, "127.0.0.1", self.storage.settings.socks_port)
            elif mode == ConnectionMode.TUN_VPN.value:
                self.tun_mgr.start(self.storage.settings.socks_port, srv.address)
            if self.storage.settings.rotating.enabled:
                self.rotator.start()
        except Exception as exc:
            self.core.stop()
            self.sys_proxy.disable()
            self.tun_mgr.stop()
            QMessageBox.warning(self, "Connection Failed", str(exc))
        self._update_connection_ui()
        self.refresh_server_list()

    def disconnect_core(self) -> None:
        self.rotator.stop()
        self.tun_mgr.stop()
        self.sys_proxy.disable()
        self.core.stop()
        self._update_connection_ui()
        self.refresh_server_list()

    def restart_connection(self) -> None:
        if self.core.is_running and self.core.current_profile:
            sid = self.core.current_profile.id
            self.disconnect_core()
            self.connect_server_by_id(sid)

    def _on_rotate_server(self, srv: ServerProfile) -> None:
        if self.core.is_running:
            self.connect_server_by_id(srv.id)

    def _update_connection_ui(self) -> None:
        running = self.core.is_running
        self.btn_connect.setProperty("connected", "true" if running else "false")
        self.btn_connect.style().unpolish(self.btn_connect)
        self.btn_connect.style().polish(self.btn_connect)
        if running and self.core.current_profile:
            self.btn_connect.setText(self._t("btn_disconnect"))
            self.btn_test_status.setText(f"{self._t('status_connected')} ({self.core.current_profile.remarks})")
            if self.tray:
                self.tray.update_state(True, self.core.current_profile.remarks)
        else:
            self.btn_connect.setText(self._t("btn_connect"))
            self.btn_test_status.setText(self._t("status_disconnected"))
            self.lbl_speed.setText("↑ 0 B/s  ↓ 0 B/s")
            if self.tray:
                self.tray.update_state(False)

    def _on_stats_ui(self, st: TrafficStats) -> None:
        self.lbl_speed.setText(f"↑ {format_speed(st.proxy_up_bps)}  ↓ {format_speed(st.proxy_down_bps)}")

    def test_active_connection(self) -> None:
        if not self.core.is_running:
            return
        self.btn_test_status.setText(self._t("status_testing"))
        port = self.storage.settings.http_port
        self._run_worker(
            lambda: test_http_delay(port),
            on_ok=lambda ms: self.btn_test_status.setText(
                f"Connected — Real Delay: {ms} ms" if ms > 0 else "Connected — Delay test failed"
            ),
        )

    # ---- Import / Export / CRUD ----

    def import_uri_text(self, text: str) -> int:
        profiles = parse_batch(text)
        if not profiles:
            return 0
        count = self.storage.add_servers(profiles)
        self.refresh_server_list()
        return count

    def import_from_clipboard(self) -> None:
        txt = QApplication.clipboard().text()
        count = self.import_uri_text(txt)
        if count:
            QMessageBox.information(self, "Imported", f"Imported {count} server config(s) from clipboard.")
        else:
            QMessageBox.warning(self, "Import Failed", "No valid server URIs or JSON found in clipboard.")

    def import_from_qr_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select QR Image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return
        try:
            text = decode_qr_from_image(path)
            count = self.import_uri_text(text)
            QMessageBox.information(self, "QR Import", f"Imported {count} config(s) from QR image.")
        except Exception as exc:
            QMessageBox.warning(self, "QR Import Error", str(exc))

    def import_custom_json_clipboard(self) -> None:
        txt = QApplication.clipboard().text().strip()
        prof = parse_uri(txt)
        if prof and prof.protocol == ProtocolType.CUSTOM.value:
            self.storage.add_server(prof, select=True)
            self.refresh_server_list()
        else:
            QMessageBox.warning(self, "Invalid JSON", "Clipboard does not contain a valid Xray JSON config.")

    def import_custom_json_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open Xray JSON Config", "", "JSON Files (*.json);;All Files (*)")
        if not path:
            return
        try:
            raw = Path(path).read_text(encoding="utf-8")
            json.loads(raw)
            prof = ServerProfile(protocol=ProtocolType.CUSTOM.value, remarks=Path(path).stem, raw_json=raw)
            self.storage.add_server(prof, select=True)
            self.refresh_server_list()
        except Exception as exc:
            QMessageBox.warning(self, "Import Error", str(exc))

    def import_custom_json_url(self) -> None:
        url, ok = QInputDialog.getText(self, "Import Custom JSON URL", "Enter URL to Xray JSON config:")
        if not ok or not url.strip():
            return

        def _fetch() -> ServerProfile:
            r = requests.get(url.strip(), timeout=15)
            r.raise_for_status()
            json.loads(r.text)
            return ServerProfile(protocol=ProtocolType.CUSTOM.value, remarks=url.strip().rsplit("/", 1)[-1], raw_json=r.text)

        self._run_worker(
            _fetch,
            on_ok=lambda prof: (self.storage.add_server(prof, select=True), self.refresh_server_list()),
            on_err=lambda e: QMessageBox.warning(self, "Fetch Failed", e),
        )

    def open_server_editor(self, profile: ServerProfile | None = None, *, protocol: ProtocolType | None = None) -> None:
        dlg = ServerEditorDialog(profile, protocol=protocol, all_servers=self.storage.servers, parent=self)
        if dlg.exec():
            if profile is None:
                self.storage.add_server(dlg.profile, select=True)
            else:
                self.storage.update_server(dlg.profile)
            self.refresh_server_list()

    def edit_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if srv:
            self.open_server_editor(srv)

    def share_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if srv:
            QRShareDialog(srv.remarks, export_uri(srv), self).exec()

    def duplicate_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if srv:
            dup = copy.deepcopy(srv)
            dup.id = new_id()
            dup.remarks = f"{srv.remarks} (Copy)"
            self.storage.add_server(dup)
            self.refresh_server_list()

    def delete_server_by_id(self, server_id: str) -> None:
        if self.storage.settings.confirm_remove:
            ans = QMessageBox.question(self, "Delete Server", "Remove this server configuration?")
            if ans != QMessageBox.StandardButton.Yes:
                return
        self.storage.delete_server(server_id)
        self.refresh_server_list()

    def fragment_override_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if not srv:
            return
        base = self.storage.settings.fragment.to_dict()
        base.update(srv.fragment_override or {})
        dlg = FragmentSettingsDialog(FragmentSettings.from_dict(base), title=f"Fragment Override — {srv.remarks}", parent=self)
        if dlg.exec():
            srv.fragment_override = dlg.result_settings.to_dict()
            self.storage.update_server(srv)
            self.refresh_server_list()

    # ---- Testing & Bulk Actions ----

    def tcping_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if not srv:
            return
        self._run_worker(
            lambda: tcping(srv.address, srv.port),
            on_ok=lambda ms: (setattr(srv, "latency_ms", ms), self.storage.save_servers(), self.refresh_server_list()),
        )

    def realping_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        xray = self.core.get_xray_binary()
        if not srv:
            return
        if not xray:
            QMessageBox.warning(self, "Xray Missing", "Download Mahsa Xray-core first via 'Update GFW Params & Core'.")
            return
        self._run_worker(
            lambda: real_ping_profile(self.storage, xray, srv),
            on_ok=lambda ms: (setattr(srv, "latency_ms", ms), self.storage.save_servers(), self.refresh_server_list()),
        )

    def tcping_all_servers(self) -> None:
        servers = list(self.storage.servers)
        self._run_worker(
            lambda: batch_tcping(servers),
            on_ok=lambda _res: (self.storage.save_servers(), self.refresh_server_list()),
        )

    def realping_all_servers(self) -> None:
        xray = self.core.get_xray_binary()
        if not xray:
            QMessageBox.warning(self, "Xray Missing", "Download Mahsa Xray-core first via 'Update GFW Params & Core'.")
            return
        servers = list(self.storage.servers)

        def _work() -> None:
            for srv in servers:
                srv.latency_ms = real_ping_profile(self.storage, xray, srv)

        self._run_worker(_work, on_ok=lambda _: (self.storage.save_servers(), self.refresh_server_list()))

    def sort_by_results(self) -> None:
        self.storage.sort_servers_by_latency()
        self.refresh_server_list()

    def remove_duplicates(self) -> None:
        n = self.storage.delete_duplicate_servers()
        self.refresh_server_list()
        QMessageBox.information(self, "Cleaned", f"Removed {n} duplicate config(s).")

    def remove_invalid(self) -> None:
        n = self.storage.delete_invalid_servers()
        self.refresh_server_list()
        QMessageBox.information(self, "Cleaned", f"Removed {n} invalid/timeout config(s).")

    def remove_all_servers(self) -> None:
        if self.storage.settings.confirm_remove:
            ans = QMessageBox.question(self, "Delete All", "Remove all server configurations in this view?")
            if ans != QMessageBox.StandardButton.Yes:
                return
        self.storage.delete_all_servers(subscription_id=self._active_sub_filter)
        self.refresh_server_list()

    def export_all_to_clipboard(self) -> None:
        txt = export_batch(self.storage.servers)
        QApplication.clipboard().setText(txt)
        QMessageBox.information(self, "Exported", "Exported all non-custom server URIs to clipboard.")

    def update_all_subs(self) -> None:
        proxy_p = self.storage.settings.http_port if self.core.is_running else None
        self._run_worker(
            lambda: update_all_subscriptions(self.storage, http_proxy_port=proxy_p),
            on_ok=lambda res: (
                self.refresh_tabs(),
                self.refresh_server_list(),
                QMessageBox.information(self, "Subscriptions Updated", str(res) or "No enabled subscriptions."),
            ),
        )

    # ---- Feature Dialog Openers ----

    def open_global_fragment_dialog(self) -> None:
        dlg = FragmentSettingsDialog(self.storage.settings.fragment, parent=self)
        if dlg.exec():
            self.storage.settings.fragment = dlg.result_settings
            self.storage.save_settings()
            if self.core.is_running:
                self.restart_connection()

    def open_filter_dialog(self) -> None:
        dlg = ConfigFilterDialog(self._filter_protocols, self._filter_only_ok, self)
        if dlg.exec():
            self._filter_protocols = dlg.selected_protocols
            self._filter_only_ok = dlg.only_tested_ok
            self.refresh_server_list()

    def open_free_configs_dialog(self) -> None:
        proxy_p = self.storage.settings.http_port if self.core.is_running else None
        dlg = FreeAndRotatingDialog(
            self.storage,
            rotate_now_cb=lambda: self.rotator.rotate_now("manual"),
            http_proxy_port=proxy_p,
            parent=self,
        )
        dlg.exec()
        self.refresh_tabs()
        self.refresh_server_list()

    def open_warp_dialog(self, mode: str = "add") -> None:
        proxy_p = self.storage.settings.http_port if self.core.is_running else None
        dlg = WarpDialog(self.storage.warp, mode=mode, http_proxy_port=proxy_p, parent=self)
        if dlg.exec():
            if mode == "internal" and dlg.result_warp:
                self.storage.warp = dlg.result_warp
                self.storage.save_warp()
            elif dlg.result_server:
                self.storage.add_server(dlg.result_server, select=True)
                self.refresh_server_list()

    def open_masque_dialog(self) -> None:
        dlg = MasqueDialog(self)
        if dlg.exec() and dlg.result_server:
            self.storage.add_server(dlg.result_server, select=True)
            self.refresh_server_list()

    def open_youtube_dialog(self) -> None:
        dlg = YouTubeConfigDialog(
            isp=self.storage.settings.isp,
            socks_port=self.storage.settings.socks_port,
            http_port=self.storage.settings.http_port,
            parent=self,
        )
        if dlg.exec() and dlg.result_server:
            self.storage.add_server(dlg.result_server, select=True)
            self.refresh_server_list()

    def open_telegram_proxy_dialog(self) -> None:
        proxy_p = self.storage.settings.http_port if self.core.is_running else None
        TelegramProxyDialog(socks_port=self.storage.settings.socks_port, http_proxy_port=proxy_p, parent=self).exec()

    def open_donate_dialog(self) -> None:
        DonateConfigDialog(self.storage.get_selected_server(), self).exec()

    def open_dns_scanner_dialog(self) -> None:
        def _apply(remote_dns: str, vpn_dns: str) -> None:
            self.storage.settings.remote_dns = remote_dns
            self.storage.settings.vpn_dns = vpn_dns
            self.storage.save_settings()

        DnsScannerDialog(apply_dns_cb=_apply, parent=self).exec()

    def open_ip_scanner_dialog(self) -> None:
        def _apply_ip(ip: str) -> None:
            srv = self.storage.get_selected_server()
            if srv and srv.protocol != ProtocolType.CUSTOM.value:
                srv.address = ip
                self.storage.update_server(srv)
            self.storage.warp.ip = ip
            self.storage.save_warp()
            self.refresh_server_list()

        CdnIpScannerDialog(apply_ip_cb=_apply_ip, parent=self).exec()

    def open_network_tools_dialog(self) -> None:
        NetworkToolsDialog(socks_port=self.storage.settings.socks_port, http_port=self.storage.settings.http_port, parent=self).exec()

    def open_speed_test_dialog(self) -> None:
        SpeedTestDialog(self.storage.settings.http_port, self).exec()

    def open_psiphon_dialog(self) -> None:
        dlg = PsiphonSettingsDialog(self.storage.settings.psiphon, self)
        if dlg.exec():
            self.storage.settings.psiphon = dlg.result_settings
            self.storage.save_settings()

    def open_subscriptions_dialog(self) -> None:
        proxy_p = self.storage.settings.http_port if self.core.is_running else None
        dlg = SubscriptionManagerDialog(self.storage, http_proxy_port=proxy_p, parent=self)
        dlg.exec()
        if dlg.changed:
            self.refresh_tabs()
            self.refresh_server_list()

    def open_routing_dialog(self) -> None:
        dlg = RoutingAndPerAppDialog(self.storage, self)
        if dlg.exec():
            self.chk_ads_block.blockSignals(True)
            self.chk_malicious_block.blockSignals(True)
            self.chk_ads_block.setChecked(self.storage.routing.ads_block_enabled)
            self.chk_malicious_block.setChecked(self.storage.routing.malicious_block_enabled)
            self.chk_ads_block.blockSignals(False)
            self.chk_malicious_block.blockSignals(False)
            if self.core.is_running:
                self.restart_connection()

    def open_geo_assets_dialog(self) -> None:
        GeoAssetsDialog(self.assets_mgr, self).exec()

    def open_backup_dialog(self) -> None:
        dlg = BackupRestoreDialog(self.storage, self)
        dlg.exec()
        if dlg.restored:
            self.apply_theme_and_language()
            self.refresh_tabs()
            self.refresh_server_list()

    def open_update_dialog(self) -> None:
        UpdateCoreAndGfwDialog(self.storage, self.core, self.assets_mgr, self).exec()

    def open_settings_dialog(self) -> None:
        dlg = SettingsDialog(self.storage, self)
        if dlg.exec():
            self.apply_theme_and_language()
            if self.core.is_running:
                self.restart_connection()

    def open_logcat_dialog(self) -> None:
        LogcatDialog(self.core, self).exec()

    def open_about_dialog(self) -> None:
        AboutAndHelpDialog(self.assets_mgr, self).exec()

    # ---- Window / Tray Lifecycle ----

    def toggle_window_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def quit_app(self) -> None:
        self._force_quit = True
        self.disconnect_core()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if not self._force_quit and self.storage.settings.minimize_to_tray and self.tray and self.tray.isVisible():
            self.hide()
            event.ignore()
            return
        self.disconnect_core()
        event.accept()
