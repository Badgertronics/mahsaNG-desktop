"""Main Window for MahsaNG Desktop — iconic, non-blocking async, multi-select, sortable, v2rayN shortcuts."""

from __future__ import annotations

import copy
import json
import os
import threading
from enum import Enum
from pathlib import Path

import requests
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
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
from mahsa.constants import ConnectionMode, ProtocolType, get_bundled_assets_dir
from mahsa.core.assets_manager import AssetsManager
from mahsa.core.system_net import SystemProxyManager, TunManager, restart_with_privileges
from mahsa.core.xray_manager import CoreManager, TrafficStats, format_speed
from mahsa.i18n import is_rtl, tr, tr_help
from mahsa.models import FragmentSettings, ServerProfile, new_id
from mahsa.parsers.uri_parser import export_batch, export_uri, parse_batch, parse_uri
from mahsa.services.free_configs import RotatingConfigEngine
from mahsa.services.qr_utils import decode_qr_from_image
from mahsa.services.speedtest import batch_real_ping, batch_tcping, test_http_delay
from mahsa.services.subscriptions import update_all_subscriptions
from mahsa.services.updater import UpdateInfo, check_app_update, find_cached_update_asset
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
from mahsa.ui.dialogs.subscription_dialog import ConfigFilterDialog, SubscriptionManagerDialog
from mahsa.ui.dialogs.warp_dialog import MasqueDialog, WarpDialog
from mahsa.ui.dialogs.youtube_dialog import YouTubeConfigDialog
from mahsa.ui.icons import get_icon
from mahsa.ui.theme import get_stylesheet
from mahsa.ui.tray import MahsaTrayIcon
from mahsa.ui.widgets.modern_controls import HelpBadge, ToggleSwitch, UpdateBanner
from mahsa.ui.widgets.qr_dialog import QRShareDialog
from mahsa.ui.widgets.server_list import ServerTableWidget
from mahsa.ui.widgets.spinner import LoadingBanner, SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class ConnState(str, Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTING = "disconnecting"


class MainWindow(QMainWindow, WorkerMixin):
    stats_updated = Signal(object)
    rotate_requested = Signal(object)
    ping_cell_updated = Signal(str, int)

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
            check_health_fn=lambda: test_http_delay(self.core.active_http_port, timeout=6.0),
            switch_server_fn=lambda srv: self.rotate_requested.emit(srv),
            log_fn=self.core.emit_log,
        )

        self._filter_protocols: set[str] = set()
        self._filter_only_ok: bool = False
        self._active_sub_filter: str | None = None
        self._force_quit = False
        self._conn_state: ConnState = ConnState.DISCONNECTED
        self._pending_reconnect_id: str = ""
        self._ping_cancel = threading.Event()
        self.tray: MahsaTrayIcon | None = None
        self._free_dialog: FreeAndRotatingDialog | None = None
        self._latest_update_info: UpdateInfo | None = None
        self._section_headers: list[tuple[str, QLabel]] = []
        self._help_badges: list[tuple[str, HelpBadge]] = []

        self.icon_path = get_bundled_assets_dir() / "icon.png"
        if self.icon_path.exists():
            self.setWindowIcon(QIcon(str(self.icon_path)))

        self.resize(1240, 780)
        self.stats_updated.connect(self._on_stats_ui)
        self.rotate_requested.connect(self._on_rotate_server)
        self.core.add_stats_listener(lambda st: self.stats_updated.emit(st))

        self._build_ui()
        self.ping_cell_updated.connect(self.server_table.update_server_latency)
        self._setup_shortcuts()
        self.apply_theme_and_language()
        self.refresh_tabs()
        self.refresh_server_list()

        # Watchdog: detect unexpected Xray exit and cleanly restore UI + proxy
        self._watchdog = QTimer(self)
        self._watchdog.setInterval(1500)
        self._watchdog.timeout.connect(self._check_core_health)
        self._watchdog.start()

        if enable_tray and MahsaTrayIcon.isSystemTrayAvailable():
            self.tray = MahsaTrayIcon(self, self.icon_path if self.icon_path.exists() else None)
            self.tray.show()

        if self.storage.settings.auto_connect_on_start and self.storage.get_selected_server():
            self.connect_selected()

        if self.storage.settings.auto_check_updates and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QTimer.singleShot(2500, self.check_app_updates_silent)

    # ---- UI Construction ----

    def _t(self, key: str) -> str:
        return tr(key, self.storage.settings.language)

    def _h(self, key: str) -> str:
        return tr_help(key, self.storage.settings.language)

    def _make_help_badge(self, help_key: str, *, size: int = 18) -> HelpBadge:
        badge = HelpBadge(self._h(help_key), self, size=size)
        self._help_badges.append((help_key, badge))
        return badge

    def _add_sidebar_row(self, widget: QWidget, help_key: str) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 2, 0)
        row.setSpacing(4)
        row.addWidget(widget, 1)
        row.addWidget(self._make_help_badge(help_key, size=16))
        self.nav_layout.addLayout(row)

    def _add_sidebar_section(self, title_key: str, help_key: str) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(6, 8, 4, 2)
        row.setSpacing(6)
        lbl = QLabel(self._t(title_key))
        lbl.setObjectName("sectionHeader")
        row.addWidget(lbl, 1)
        row.addWidget(self._make_help_badge(help_key))
        self.nav_layout.addLayout(row)
        self._section_headers.append((title_key, lbl))

    def _icon_color(self) -> str:
        return "#047857" if self.storage.settings.theme == "light" else "#34d399"

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Left Sidebar (Modern Grouped MahsaNG Drawer) ----
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(244)
        side_outer = QVBoxLayout(self.sidebar)
        side_outer.setContentsMargins(10, 12, 10, 10)
        side_outer.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(6, 4, 6, 8)
        if self.icon_path.exists():
            lbl_ico = QLabel()
            lbl_ico.setPixmap(QPixmap(str(self.icon_path)).scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            brand_row.addWidget(lbl_ico)
        self.lbl_brand = QLabel(f"{__app_name__}\nv{__version__}")
        self.lbl_brand.setStyleSheet("font-size: 14px; font-weight: 700; color: #34d399;")
        brand_row.addWidget(self.lbl_brand, 1)
        side_outer.addLayout(brand_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_container = QWidget()
        self.nav_layout = QVBoxLayout(nav_container)
        self.nav_layout.setContentsMargins(0, 0, 4, 0)
        self.nav_layout.setSpacing(2)
        scroll.setWidget(nav_container)
        side_outer.addWidget(scroll, 1)

        # Protection Section (Modern ToggleSwitches + per-option '?' badges)
        self._add_sidebar_section("section_protection", "protection")
        self.chk_ads_block = ToggleSwitch(self._t("nav_ads_block"))
        self.chk_ads_block.setChecked(self.storage.routing.ads_block_enabled)
        self.chk_ads_block.toggled.connect(self._on_ads_toggled)
        self._add_sidebar_row(self.chk_ads_block, "opt_ads_block")

        self.chk_malicious_block = ToggleSwitch(self._t("nav_malicious_block"))
        self.chk_malicious_block.setChecked(self.storage.routing.malicious_block_enabled)
        self.chk_malicious_block.toggled.connect(self._on_malicious_toggled)
        self._add_sidebar_row(self.chk_malicious_block, "opt_malicious_block")

        self._nav_buttons: list[tuple[str, str, str, QPushButton]] = []
        grouped_nav = [
            (
                "section_configs",
                "configs",
                [
                    ("nav_free_configs", "free", "opt_free_configs", self.open_free_configs_dialog),
                    ("nav_warp_generate", "warp", "opt_warp_generate", lambda: self.open_warp_dialog("add")),
                    ("nav_warp_setup", "warp", "opt_warp_setup", lambda: self.open_warp_dialog("internal")),
                    ("nav_masque", "masque", "opt_masque", self.open_masque_dialog),
                    ("nav_youtube", "youtube", "opt_youtube", self.open_youtube_dialog),
                    ("nav_telegram_proxy", "telegram", "opt_telegram_proxy", self.open_telegram_proxy_dialog),
                    ("nav_donate", "donate", "opt_donate", self.open_donate_dialog),
                ],
            ),
            (
                "section_bypass",
                "bypass",
                [
                    ("nav_tunnel", "chain", "opt_tunnel", lambda: self.open_server_editor(protocol=ProtocolType.CHAIN)),
                    ("nav_psiphon", "psiphon", "opt_psiphon", self.open_psiphon_dialog),
                    ("nav_subscriptions", "sub", "opt_subscriptions", self.open_subscriptions_dialog),
                    ("nav_routing", "route", "opt_routing", self.open_routing_dialog),
                    ("nav_geo_assets", "geo", "opt_geo_assets", self.open_geo_assets_dialog),
                ],
            ),
            (
                "section_scanners",
                "scanners",
                [
                    ("nav_dns_scanner", "dns", "opt_dns_scanner", self.open_dns_scanner_dialog),
                    ("nav_ip_scanner", "radar", "opt_ip_scanner", self.open_ip_scanner_dialog),
                    ("nav_network_tools", "network", "opt_network_tools", self.open_network_tools_dialog),
                ],
            ),
            (
                "section_system",
                "system",
                [
                    ("nav_update", "update", "opt_update", self.open_update_dialog),
                    ("nav_app_update", "download", "opt_app_update", self.open_app_update_dialog),
                    ("nav_backup", "backup", "opt_backup", self.open_backup_dialog),
                    ("nav_settings", "settings", "opt_settings", self.open_settings_dialog),
                    ("nav_logcat", "log", "opt_logcat", self.open_logcat_dialog),
                    ("nav_about", "info", "opt_about", self.open_about_dialog),
                ],
            ),
        ]
        for sec_key, help_key, items in grouped_nav:
            self._add_sidebar_section(sec_key, help_key)
            for key, ico_name, opt_help_key, handler in items:
                btn = QPushButton(get_icon(ico_name, self._icon_color(), 16), f" {self._t(key)}")
                btn.setObjectName("navBtn")
                btn.setToolTip(self._h(opt_help_key))
                btn.clicked.connect(handler)
                self._add_sidebar_row(btn, opt_help_key)
                self._nav_buttons.append((key, ico_name, opt_help_key, btn))
        self.nav_layout.addStretch(1)

        outer.addWidget(self.sidebar)

        # ---- Right Main Area ----
        right_w = QWidget()
        right_l = QVBoxLayout(right_w)
        right_l.setContentsMargins(0, 0, 0, 0)
        right_l.setSpacing(0)
        outer.addWidget(right_w, 1)

        # Iconic Top Toolbar
        toolbar = QFrame()
        toolbar.setObjectName("toolbarBar")
        tb_l = QHBoxLayout(toolbar)
        tb_l.setContentsMargins(10, 8, 10, 8)
        tb_l.setSpacing(6)

        self.btn_add = QPushButton(get_icon("add", "#ffffff", 16), "")
        self.btn_add.setObjectName("addIconBtn")
        self.btn_add.setToolTip("Add / Import Config (Ctrl+V clipboard)")
        self.btn_add.setMenu(self._build_add_menu())

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(self._t("search_placeholder"))
        self.ed_search.textChanged.connect(lambda _: self.refresh_server_list())

        self.btn_ping_quick = QPushButton(get_icon("ping", "#38bdf8", 16), "")
        self.btn_ping_quick.setObjectName("iconBtn")
        self.btn_ping_quick.setToolTip("TCP Ping Selected / All (Ctrl+P)")
        self.btn_ping_quick.clicked.connect(self.tcping_selected_or_all)

        self.btn_realping_quick = QPushButton(get_icon("speed", "#34d399", 16), "")
        self.btn_realping_quick.setObjectName("iconBtn")
        self.btn_realping_quick.setToolTip("Real Delay Test Selected / All (Ctrl+R)")
        self.btn_realping_quick.clicked.connect(self.realping_selected_or_all)

        self.btn_sort_quick = QPushButton(get_icon("sort", "#a78bfa", 16), "")
        self.btn_sort_quick.setObjectName("iconBtn")
        self.btn_sort_quick.setToolTip("Sort by Ping (Ctrl+S)")
        self.btn_sort_quick.clicked.connect(self.sort_by_results)

        self.btn_filter = QPushButton(get_icon("filter", "#94a3b8", 16), "")
        self.btn_filter.setObjectName("iconBtn")
        self.btn_filter.setToolTip("Filter Protocols & Results")
        self.btn_filter.clicked.connect(self.open_filter_dialog)

        self.btn_fragment = QPushButton(get_icon("fragment", "#fbbf24", 16), "")
        self.btn_fragment.setObjectName("iconBtn")
        self.btn_fragment.setToolTip("Fragment / Fake Host / WARP Chaining (Ctrl+G)")
        self.btn_fragment.clicked.connect(self.open_global_fragment_dialog)

        self.cb_mode = QComboBox()
        self.cb_mode.addItem(self._t("mode_system_proxy"), ConnectionMode.SYSTEM_PROXY.value)
        self.cb_mode.addItem(self._t("mode_tun_vpn"), ConnectionMode.TUN_VPN.value)
        self.cb_mode.addItem(self._t("mode_proxy_only"), ConnectionMode.PROXY_ONLY.value)
        midx = self.cb_mode.findData(self.storage.settings.connection_mode)
        if midx >= 0:
            self.cb_mode.setCurrentIndex(midx)
        self.cb_mode.currentIndexChanged.connect(self._on_mode_changed)

        self.btn_tools = QPushButton(get_icon("tools", "#34d399", 16), "")
        self.btn_tools.setObjectName("iconBtn")
        self.btn_tools.setToolTip("Tools & Bulk Actions")
        self.btn_tools.setMenu(self._build_tools_menu())

        tb_l.addWidget(self.btn_add)
        tb_l.addWidget(self.ed_search, 1)
        tb_l.addWidget(self.btn_ping_quick)
        tb_l.addWidget(self.btn_realping_quick)
        tb_l.addWidget(self.btn_sort_quick)
        tb_l.addWidget(self.btn_filter)
        tb_l.addWidget(self.btn_fragment)
        tb_l.addWidget(self.cb_mode)
        tb_l.addWidget(self._make_help_badge("mode"))
        tb_l.addWidget(self.btn_tools)
        tb_l.addWidget(self._make_help_badge("toolbar"))
        right_l.addWidget(toolbar)

        # Auto-Update Notification Banner (shown when a newer GitHub release is found)
        self.update_banner = UpdateBanner(self)
        self.update_banner.update_clicked.connect(self.open_app_update_dialog)
        right_l.addWidget(self.update_banner)

        # Animated Loading Banner (shown during async ping/sub/connect operations)
        self.loading_banner = LoadingBanner(self)
        right_l.addWidget(self.loading_banner)

        # Subscription Group Tabs + '?' Help Badge
        sub_row_w = QWidget()
        sub_row_l = QHBoxLayout(sub_row_w)
        sub_row_l.setContentsMargins(10, 2, 12, 0)
        sub_row_l.setSpacing(6)
        self.sub_tabs = QTabBar()
        self.sub_tabs.setExpanding(False)
        self.sub_tabs.currentChanged.connect(self._on_sub_tab_changed)
        sub_row_l.addWidget(self.sub_tabs, 1)
        sub_row_l.addWidget(self._make_help_badge("sub_tabs"))
        right_l.addWidget(sub_row_w)

        # Server Table + Header Strip with '?' Help Badge
        content_wrap = QWidget()
        cw_l = QVBoxLayout(content_wrap)
        cw_l.setContentsMargins(12, 6, 12, 8)
        cw_l.setSpacing(6)

        srv_hdr = QHBoxLayout()
        srv_hdr.setContentsMargins(2, 0, 2, 0)
        self.lbl_servers_header = QLabel(self._t("servers_header"))
        self.lbl_servers_header.setObjectName("sectionHeader")
        self.lbl_servers_count = QLabel("")
        self.lbl_servers_count.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600;")
        srv_hdr.addWidget(self.lbl_servers_header)
        srv_hdr.addWidget(self.lbl_servers_count)
        srv_hdr.addWidget(self._make_help_badge("servers"))
        srv_hdr.addStretch(1)
        cw_l.addLayout(srv_hdr)

        self.server_table = ServerTableWidget()
        self.server_table.server_selected.connect(self._on_server_selected)
        self.server_table.server_connect_requested.connect(self.connect_server_by_id)
        self.server_table.server_edit_requested.connect(self.edit_server_by_id)
        self.server_table.server_share_requested.connect(self.share_server_by_id)
        self.server_table.server_duplicate_requested.connect(self.duplicate_servers_by_ids)
        self.server_table.server_tcping_requested.connect(self.tcping_servers_by_ids)
        self.server_table.server_realping_requested.connect(self.realping_servers_by_ids)
        self.server_table.server_fragment_requested.connect(self.fragment_override_by_id)
        self.server_table.server_delete_requested.connect(self.delete_servers_by_ids)
        cw_l.addWidget(self.server_table, 1)
        right_l.addWidget(content_wrap, 1)

        # Bottom Status Bar + Spinner + Connect Button
        status_bar = QFrame()
        status_bar.setObjectName("statusBarFrame")
        sb_l = QHBoxLayout(status_bar)
        sb_l.setContentsMargins(14, 10, 14, 10)
        sb_l.setSpacing(10)

        self.conn_spinner = SpinnerWidget(18, "#34d399", self)

        self.btn_test_status = QPushButton(self._t("status_disconnected"))
        self.btn_test_status.setObjectName("statusBtn")
        self.btn_test_status.setFlat(True)
        self.btn_test_status.setToolTip("Click to test active connection delay")
        self.btn_test_status.clicked.connect(self.test_active_connection)

        self.lbl_speed = QLabel("↑ 0 B/s  ↓ 0 B/s")
        self.lbl_speed.setObjectName("speedPill")

        self.lbl_rot_badge = QLabel("")
        self.lbl_rot_badge.setStyleSheet("color: #34d399; font-weight: 600; background: transparent;")
        self.lbl_rot_badge.setVisible(False)

        self.btn_connect = QPushButton(get_icon("connect", "#042f2e", 16), f" {self._t('btn_connect')}")
        self.btn_connect.setObjectName("connectBtn")
        self.btn_connect.setProperty("connected", "false")
        self.btn_connect.setToolTip("Connect / Disconnect (Enter / Ctrl+Shift+D)")
        self.btn_connect.clicked.connect(self.toggle_connection)

        sb_l.addWidget(self.conn_spinner)
        sb_l.addWidget(self.btn_test_status, 1)
        sb_l.addWidget(self._make_help_badge("status_dock"))
        sb_l.addWidget(self.lbl_rot_badge)
        sb_l.addWidget(self.lbl_speed)
        sb_l.addWidget(self.btn_connect)
        right_l.addWidget(status_bar)

    def _build_add_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(get_icon("copy", "#34d399"), f"{self._t('menu_import_clipboard')}\tCtrl+V", self.import_from_clipboard)
        menu.addAction(get_icon("qr", "#34d399"), self._t("menu_import_qr"), self.import_from_qr_image)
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
        menu.addAction(get_icon("sub", "#34d399"), f"{self._t('menu_update_subs')}\tCtrl+U", self.update_all_subs)
        menu.addAction(get_icon("ping", "#38bdf8"), f"TCP Ping Selected / All\tCtrl+P", self.tcping_selected_or_all)
        menu.addAction(get_icon("speed", "#34d399"), f"Real Delay Selected / All\tCtrl+R", self.realping_selected_or_all)
        menu.addAction(get_icon("sort", "#a78bfa"), f"{self._t('menu_sort_results')}\tCtrl+S", self.sort_by_results)
        menu.addAction(get_icon("speed", "#fbbf24"), f"{self._t('menu_speed_test')}\tCtrl+T", self.open_speed_test_dialog)
        menu.addSeparator()
        menu.addAction(get_icon("trash", "#f87171"), self._t("menu_del_dup"), self.remove_duplicates)
        menu.addAction(get_icon("trash", "#f87171"), self._t("menu_del_invalid"), self.remove_invalid)
        menu.addAction(get_icon("trash", "#ef4444"), self._t("menu_del_all"), self.remove_all_servers)
        menu.addSeparator()
        menu.addAction(get_icon("copy", "#34d399"), f"Export Selected / All\tCtrl+C", self.export_selected_or_all)
        menu.addAction(get_icon("refresh", "#fbbf24"), f"{self._t('menu_restart_service')}\tCtrl+Shift+R", self.restart_connection)
        return menu

    def _setup_shortcuts(self) -> None:
        bindings = [
            ("Ctrl+A", self.select_all_servers),
            ("Ctrl+R", self.realping_selected_or_all),
            ("Ctrl+P", self.tcping_selected_or_all),
            ("Ctrl+V", self.import_from_clipboard),
            ("Ctrl+C", self.export_selected_or_all),
            ("Ctrl+E", self.edit_selected_server),
            ("F2", self.edit_selected_server),
            ("Ctrl+D", self.duplicate_selected_servers),
            ("Delete", self.delete_selected_servers),
            ("Ctrl+Return", self.connect_selected),
            ("Ctrl+Shift+D", self.disconnect_core),
            ("Ctrl+Shift+R", self.restart_connection),
            ("Ctrl+U", self.update_all_subs),
            ("Ctrl+S", self.sort_by_results),
            ("Ctrl+F", lambda: (self.ed_search.setFocus(), self.ed_search.selectAll())),
            ("Ctrl+Q", self.share_selected_server),
            ("Ctrl+T", self.open_speed_test_dialog),
            ("Ctrl+G", self.open_global_fragment_dialog),
            ("Ctrl+L", self.open_logcat_dialog),
            ("Ctrl+,", self.open_settings_dialog),
            ("F5", self.refresh_server_list),
        ]
        self._shortcuts: list[QShortcut] = []
        for seq, handler in bindings:
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(handler)
            self._shortcuts.append(sc)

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
        for title_key, lbl in self._section_headers:
            lbl.setText(self._t(title_key))
        for help_key, badge in self._help_badges:
            badge.set_help_text(self._h(help_key))
        self.lbl_servers_header.setText(self._t("servers_header"))
        color = self._icon_color()
        for key, ico_name, opt_help_key, btn in self._nav_buttons:
            btn.setIcon(get_icon(ico_name, color, 16))
            btn.setText(f" {self._t(key)}")
            btn.setToolTip(self._h(opt_help_key))
        # Update connection mode combo texts while preserving selection
        self.cb_mode.blockSignals(True)
        self.cb_mode.setItemText(0, self._t("mode_system_proxy"))
        self.cb_mode.setItemText(1, self._t("mode_tun_vpn"))
        self.cb_mode.setItemText(2, self._t("mode_proxy_only"))
        self.cb_mode.blockSignals(False)
        # Rebuild Add & Tools menus in active language
        self.btn_add.setMenu(self._build_add_menu())
        self.btn_tools.setMenu(self._build_tools_menu())
        # Update table headers, context menu, tabs, and tray
        self.server_table.set_language(lang)
        self.refresh_tabs()
        if self.tray:
            self.tray.apply_language(lang)
        self.ed_search.setPlaceholderText(self._t("search_placeholder"))
        self.btn_add.setToolTip(self._h("opt_btn_add"))
        self.ed_search.setToolTip(self._h("opt_search"))
        self.btn_ping_quick.setToolTip(self._h("opt_tcping"))
        self.btn_realping_quick.setToolTip(self._h("opt_realping"))
        self.btn_sort_quick.setToolTip(self._h("opt_sort"))
        self.btn_filter.setToolTip(self._h("opt_filter"))
        self.btn_fragment.setToolTip(self._h("opt_fragment"))
        self.btn_tools.setToolTip(self._h("opt_tools"))
        self.cb_mode.setToolTip(self._h("mode"))
        self._update_connection_ui()

    # ---- Helpers ----

    def refresh_tabs(self) -> None:
        prev_data = self._active_sub_filter
        self.sub_tabs.blockSignals(True)
        while self.sub_tabs.count() > 0:
            self.sub_tabs.removeTab(0)
        self.sub_tabs.addTab(self._t("tab_all"))
        self.sub_tabs.setTabData(0, None)
        self.sub_tabs.addTab(self._t("tab_default"))
        self.sub_tabs.setTabData(1, "")
        restore_idx = 0
        for sub in self.storage.subscriptions:
            idx = self.sub_tabs.addTab(sub.remarks)
            self.sub_tabs.setTabData(idx, sub.id)
            if sub.id == prev_data:
                restore_idx = idx
        if prev_data == "":
            restore_idx = 1
        self.sub_tabs.setCurrentIndex(restore_idx)
        self._active_sub_filter = self.sub_tabs.tabData(restore_idx)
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
        self.lbl_servers_count.setText(f"({len(servers):,})")
        rot = self.storage.settings.rotating
        self.lbl_rot_badge.setText("🔄 Rotating ON" if rot.enabled else "")
        self.lbl_rot_badge.setVisible(bool(rot.enabled))

    def select_all_servers(self) -> None:
        self.server_table.selectAll()

    def _on_server_selected(self, server_id: str) -> None:
        self.storage.set_selected_server(server_id)

    def _on_ads_toggled(self, checked: bool) -> None:
        self.storage.routing.ads_block_enabled = checked
        self.storage.save_routing()
        if self._conn_state == ConnState.CONNECTED:
            self.restart_connection()

    def _on_malicious_toggled(self, checked: bool) -> None:
        self.storage.routing.malicious_block_enabled = checked
        self.storage.save_routing()
        if self._conn_state == ConnState.CONNECTED:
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
        if self._conn_state == ConnState.CONNECTED:
            self.restart_connection()

    # ---- Non-Blocking Async Connection Lifecycle ----

    def _check_core_health(self) -> None:
        if self._conn_state == ConnState.CONNECTED and not self.core.is_running:
            self.core.emit_log("Watchdog: core process exited unexpectedly; cleaning up proxy.")
            self.disconnect_core()

    def toggle_connection(self) -> None:
        if self._conn_state in (ConnState.CONNECTING, ConnState.DISCONNECTING):
            return
        if self._conn_state == ConnState.CONNECTED or self.core.is_running:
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
        if self._conn_state in (ConnState.CONNECTING, ConnState.DISCONNECTING):
            return
        self.storage.set_selected_server(srv.id)
        self._conn_state = ConnState.CONNECTING
        self._update_connection_ui()
        self.loading_banner.show_loading(f"Connecting to {srv.remarks}...")

        mode = self.storage.settings.connection_mode

        def _do_connect() -> ServerProfile:
            # Safely tear down any previous connection first
            for step in (self.rotator.stop, self.tun_mgr.stop, self.sys_proxy.disable, self.core.stop):
                try:
                    step()
                except Exception:
                    pass
            self.core.start(srv)
            http_p = self.core.active_http_port
            socks_p = self.core.active_socks_port
            try:
                if mode == ConnectionMode.SYSTEM_PROXY.value:
                    self.sys_proxy.enable("127.0.0.1", http_p, "127.0.0.1", socks_p)
                elif mode == ConnectionMode.TUN_VPN.value:
                    self.tun_mgr.start(socks_p, srv.address)
            except Exception:
                self.core.stop()
                self.sys_proxy.disable()
                self.tun_mgr.stop()
                raise
            return srv

        self.run_bg(
            _do_connect,
            on_ok=self._on_connect_ok,
            on_err=self._on_connect_err,
        )

    def _on_connect_ok(self, srv: ServerProfile) -> None:
        self._conn_state = ConnState.CONNECTED
        self.loading_banner.hide_loading()
        if self.storage.settings.rotating.enabled:
            self.rotator.start()
        self._update_connection_ui()
        self.server_table.set_active_server(srv.id)

    @staticmethod
    def _is_privilege_error(err: str) -> bool:
        low = (err or "").lower()
        return any(k in low for k in ("requires administrator", "root/sudo", "privilegerequirederror"))

    def _on_connect_err(self, err: str) -> None:
        self._conn_state = ConnState.DISCONNECTED
        self.loading_banner.hide_loading()
        self._update_connection_ui()
        self.server_table.set_active_server("")
        if self._is_privilege_error(err):
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Connection Failed")
            box.setText(err)
            btn_elevate = box.addButton(self._t("btn_restart_admin"), QMessageBox.ButtonRole.AcceptRole)
            btn_proxy = box.addButton(self._t("btn_switch_sys_proxy"), QMessageBox.ButtonRole.ActionRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            clicked = box.clickedButton()
            if clicked == btn_elevate:
                ok, msg = restart_with_privileges()
                if ok:
                    self.quit_app()
                    QTimer.singleShot(150, lambda: os._exit(0))
                else:
                    QMessageBox.warning(self, self._t("btn_restart_admin"), msg)
            elif clicked == btn_proxy:
                self.set_connection_mode(ConnectionMode.SYSTEM_PROXY.value)
                self.connect_selected()
            return
        QMessageBox.warning(self, "Connection Failed", err)

    def disconnect_core(self, *, sync: bool = False) -> None:
        if sync:
            for step in (self.rotator.stop, self.tun_mgr.stop, self.sys_proxy.disable, self.core.stop):
                try:
                    step()
                except Exception:
                    pass
            self._conn_state = ConnState.DISCONNECTED
            self.loading_banner.hide_loading()
            self._update_connection_ui()
            self.server_table.set_active_server("")
            return

        if self._conn_state == ConnState.DISCONNECTING:
            return
        self._conn_state = ConnState.DISCONNECTING
        self._update_connection_ui()
        self.loading_banner.show_loading("Disconnecting & restoring system proxy...")

        def _do_disconnect() -> None:
            for step in (self.rotator.stop, self.tun_mgr.stop, self.sys_proxy.disable, self.core.stop):
                try:
                    step()
                except Exception:
                    pass

        def _after_disconnect(_res=None) -> None:
            self._conn_state = ConnState.DISCONNECTED
            self.loading_banner.hide_loading()
            self._update_connection_ui()
            self.server_table.set_active_server("")
            if self._pending_reconnect_id:
                sid = self._pending_reconnect_id
                self._pending_reconnect_id = ""
                self.connect_server_by_id(sid)

        self.run_bg(_do_disconnect, on_ok=_after_disconnect, on_err=lambda _e: _after_disconnect())

    def restart_connection(self) -> None:
        if self.core.current_profile:
            self._pending_reconnect_id = self.core.current_profile.id
            self.disconnect_core()

    def _on_rotate_server(self, srv: ServerProfile) -> None:
        if self._conn_state == ConnState.CONNECTED:
            self._pending_reconnect_id = srv.id
            self.disconnect_core()

    def _update_connection_ui(self) -> None:
        state = self._conn_state
        is_conn = state == ConnState.CONNECTED
        is_busy = state in (ConnState.CONNECTING, ConnState.DISCONNECTING)

        self.btn_connect.setEnabled(not is_busy)
        self.btn_connect.setProperty("connected", "true" if is_conn else "false")
        self.btn_connect.style().unpolish(self.btn_connect)
        self.btn_connect.style().polish(self.btn_connect)

        if is_busy:
            self.conn_spinner.start()
            lbl = self._t("status_connecting") if state == ConnState.CONNECTING else "Disconnecting..."
            self.btn_connect.setText(f" {lbl}")
            self.btn_test_status.setText(lbl)
        elif is_conn and self.core.current_profile:
            self.conn_spinner.stop()
            self.btn_connect.setIcon(get_icon("disconnect", "#ffffff", 16))
            self.btn_connect.setText(f" {self._t('btn_disconnect')}")
            self.btn_test_status.setText(f"{self._t('status_connected')} ({self.core.current_profile.remarks})")
            if self.tray:
                self.tray.update_state(True, self.core.current_profile.remarks)
        else:
            self.conn_spinner.stop()
            self.btn_connect.setIcon(get_icon("connect", "#042f2e", 16))
            self.btn_connect.setText(f" {self._t('btn_connect')}")
            self.btn_test_status.setText(self._t("status_disconnected"))
            self.lbl_speed.setText("↑ 0 B/s  ↓ 0 B/s")
            if self.tray:
                self.tray.update_state(False)

    def _on_stats_ui(self, st: TrafficStats) -> None:
        if self._conn_state == ConnState.CONNECTED:
            self.lbl_speed.setText(f"↑ {format_speed(st.proxy_up_bps)}  ↓ {format_speed(st.proxy_down_bps)}")

    def test_active_connection(self) -> None:
        if self._conn_state != ConnState.CONNECTED:
            return
        self.btn_test_status.setText(self._t("status_testing"))
        self.conn_spinner.start()
        port = self.core.active_http_port if self.core.is_running else self.storage.settings.http_port
        self.run_bg(
            test_http_delay,
            port,
            on_ok=lambda ms: (
                self.conn_spinner.stop(),
                self.btn_test_status.setText(
                    f"Connected — Real Delay: {ms} ms" if ms > 0 else "Connected — Delay test failed"
                ),
            ),
            on_err=lambda _e: (self.conn_spinner.stop(), self.btn_test_status.setText("Connected — Delay test failed")),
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
        self.loading_banner.show_loading("Fetching custom JSON config...")

        def _fetch() -> ServerProfile:
            r = requests.get(url.strip(), timeout=15)
            r.raise_for_status()
            json.loads(r.text)
            return ServerProfile(protocol=ProtocolType.CUSTOM.value, remarks=url.strip().rsplit("/", 1)[-1], raw_json=r.text)

        self.run_bg(
            _fetch,
            on_ok=lambda prof: (self.loading_banner.hide_loading(), self.storage.add_server(prof, select=True), self.refresh_server_list()),
            on_err=lambda e: (self.loading_banner.hide_loading(), QMessageBox.warning(self, "Fetch Failed", e)),
        )

    def open_server_editor(self, profile: ServerProfile | None = None, *, protocol: ProtocolType | None = None) -> None:
        dlg = ServerEditorDialog(profile, protocol=protocol, all_servers=self.storage.servers, parent=self)
        if dlg.exec():
            if profile is None:
                self.storage.add_server(dlg.profile, select=True)
            else:
                self.storage.update_server(dlg.profile)
            self.refresh_server_list()

    def edit_selected_server(self) -> None:
        sid = self.server_table.current_server_id()
        if sid:
            self.edit_server_by_id(sid)

    def edit_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if srv:
            self.open_server_editor(srv)

    def share_selected_server(self) -> None:
        sid = self.server_table.current_server_id()
        if sid:
            self.share_server_by_id(sid)

    def share_server_by_id(self, server_id: str) -> None:
        srv = self.storage.get_server(server_id)
        if srv:
            QRShareDialog(srv.remarks, export_uri(srv), self).exec()

    def duplicate_selected_servers(self) -> None:
        sids = self.server_table.selected_server_ids()
        if sids:
            self.duplicate_servers_by_ids(sids)

    def duplicate_servers_by_ids(self, server_ids: list[str]) -> None:
        added = 0
        for sid in server_ids:
            srv = self.storage.get_server(sid)
            if srv:
                dup = copy.deepcopy(srv)
                dup.id = new_id()
                dup.remarks = f"{srv.remarks} (Copy)"
                self.storage.add_server(dup)
                added += 1
        if added:
            self.refresh_server_list()

    def delete_selected_servers(self) -> None:
        sids = self.server_table.selected_server_ids()
        if sids:
            self.delete_servers_by_ids(sids)

    def delete_servers_by_ids(self, server_ids: list[str]) -> None:
        if not server_ids:
            return
        if self.storage.settings.confirm_remove:
            ans = QMessageBox.question(self, "Delete Server", f"Remove {len(server_ids)} selected server configuration(s)?")
            if ans != QMessageBox.StandardButton.Yes:
                return
        for sid in server_ids:
            self.storage.delete_server(sid)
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

    # ---- Testing & Bulk Actions (Multi-Select Aware + Parallel Live Streaming) ----

    def _target_servers_for_action(self, server_ids: list[str] | None = None) -> list[ServerProfile]:
        ids = server_ids if server_ids else (self.server_table.selected_server_ids() or self.server_table.visible_server_ids())
        return self.storage.get_servers_by_ids(ids)

    def tcping_selected_or_all(self) -> None:
        self.tcping_servers_by_ids(self.server_table.selected_server_ids() or self.server_table.visible_server_ids())

    def tcping_servers_by_ids(self, server_ids: list[str]) -> None:
        targets = self._target_servers_for_action(server_ids)
        if not targets:
            return
        self._ping_cancel.clear()
        total = len(targets)
        self.loading_banner.show_loading(f"TCP Pinging {total:,} server(s) in parallel...", cancel_cb=self._ping_cancel.set)

        def _work(progress_cb=None):
            ok_count = 0

            def _on_each(srv: ServerProfile, ms: int, done: int, tot: int):
                nonlocal ok_count
                if ms > 0:
                    ok_count += 1
                self.ping_cell_updated.emit(srv.id, ms)
                if progress_cb and (done == tot or done % 10 == 0 or tot <= 30):
                    progress_cb(
                        int((done / max(1, tot)) * 100),
                        f"TCP Ping: {done:,}/{tot:,} ({ok_count:,} reachable)",
                    )

            return batch_tcping(targets, max_workers=64, cancel_event=self._ping_cancel, result_cb=_on_each)

        self.run_bg(
            _work,
            pass_progress=True,
            cancel_event=self._ping_cancel,
            on_progress=lambda _p, m: self.loading_banner.update_text(m),
            on_ok=lambda _res: (self.loading_banner.hide_loading(), self.storage.save_servers()),
            on_err=lambda _e: self.loading_banner.hide_loading(),
        )

    def realping_selected_or_all(self) -> None:
        self.realping_servers_by_ids(self.server_table.selected_server_ids() or self.server_table.visible_server_ids())

    def realping_servers_by_ids(self, server_ids: list[str]) -> None:
        xray = self.core.get_xray_binary()
        if not xray:
            QMessageBox.warning(self, "Xray Missing", "Download Mahsa Xray-core first via 'Core & GFW Update'.")
            return
        targets = self._target_servers_for_action(server_ids)
        if not targets:
            return
        self._ping_cancel.clear()
        total = len(targets)
        self.loading_banner.show_loading(
            f"Real Delay testing {total:,} server(s) in parallel...",
            cancel_cb=self._ping_cancel.set,
        )

        def _work(progress_cb=None):
            ok_count = 0

            def _on_each(srv: ServerProfile, ms: int, done: int, tot: int):
                nonlocal ok_count
                if ms > 0:
                    ok_count += 1
                self.ping_cell_updated.emit(srv.id, ms)
                if progress_cb and (done == tot or done % 5 == 0 or tot <= 30):
                    progress_cb(
                        int((done / max(1, tot)) * 100),
                        f"Real Delay: {done:,}/{tot:,} ({ok_count:,} OK)",
                    )

            return batch_real_ping(
                self.storage,
                xray,
                targets,
                batch_size=32,
                timeout=4.5,
                cancel_event=self._ping_cancel,
                result_cb=_on_each,
            )

        self.run_bg(
            _work,
            pass_progress=True,
            cancel_event=self._ping_cancel,
            on_progress=lambda _p, m: self.loading_banner.update_text(m),
            on_ok=lambda _res: (self.loading_banner.hide_loading(), self.storage.save_servers()),
            on_err=lambda _e: self.loading_banner.hide_loading(),
        )

    def sort_by_results(self) -> None:
        self.storage.sort_servers_by_latency()
        self.refresh_server_list()
        self.server_table.sortItems(4, Qt.SortOrder.AscendingOrder)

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

    def export_selected_or_all(self) -> None:
        targets = self._target_servers_for_action()
        txt = export_batch(targets)
        QApplication.clipboard().setText(txt)
        QMessageBox.information(self, "Exported", f"Exported {len(targets)} server URI(s) to clipboard.")

    def update_all_subs(self) -> None:
        proxy_p = self.core.active_http_port if self.core.is_running else None
        self.loading_banner.show_loading("Updating all subscriptions...")
        self.run_bg(
            update_all_subscriptions,
            self.storage,
            http_proxy_port=proxy_p,
            on_ok=lambda res: (
                self.loading_banner.hide_loading(),
                self.refresh_tabs(),
                self.refresh_server_list(),
                QMessageBox.information(self, "Subscriptions Updated", str(res) or "No enabled subscriptions."),
            ),
            on_err=lambda e: (self.loading_banner.hide_loading(), QMessageBox.warning(self, "Update Error", e)),
        )

    # ---- Feature Dialog Openers ----

    def open_global_fragment_dialog(self) -> None:
        dlg = FragmentSettingsDialog(self.storage.settings.fragment, parent=self)
        if dlg.exec():
            self.storage.settings.fragment = dlg.result_settings
            self.storage.save_settings()
            if self._conn_state == ConnState.CONNECTED:
                self.restart_connection()

    def open_filter_dialog(self) -> None:
        dlg = ConfigFilterDialog(self._filter_protocols, self._filter_only_ok, self)
        if dlg.exec():
            self._filter_protocols = dlg.selected_protocols
            self._filter_only_ok = dlg.only_tested_ok
            self.refresh_server_list()

    def open_free_configs_dialog(self) -> None:
        proxy_p = self.core.active_http_port if self.core.is_running else None
        dlg = FreeAndRotatingDialog(
            self.storage,
            rotate_now_cb=lambda: self.rotator.rotate_now("manual"),
            http_proxy_port=proxy_p,
            parent=self,
        )
        # Live update main window immediately while dialog is still open!
        dlg.configs_updated.connect(lambda _n: (self.refresh_tabs(), self.refresh_server_list()))
        self._free_dialog = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def open_warp_dialog(self, mode: str = "add") -> None:
        proxy_p = self.core.active_http_port if self.core.is_running else None
        dlg = WarpDialog(self.storage.warp, mode=mode, http_proxy_port=proxy_p, parent=self)
        if dlg.exec():
            if mode == "internal" and dlg.result_warp:
                self.storage.warp = dlg.result_warp
                self.storage.save_warp()
            elif dlg.result_server:
                self.storage.add_server(dlg.result_server, select=True)
                self.refresh_server_list()

    def open_masque_dialog(self) -> None:
        proxy_p = self.core.active_http_port if self.core.is_running else None
        dlg = MasqueDialog(http_proxy_port=proxy_p, parent=self)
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
        proxy_p = self.core.active_http_port if self.core.is_running else None
        socks_p = self.core.active_socks_port if self.core.is_running else self.storage.settings.socks_port
        TelegramProxyDialog(socks_port=socks_p, http_proxy_port=proxy_p, parent=self).exec()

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
        socks_p = self.core.active_socks_port if self.core.is_running else self.storage.settings.socks_port
        http_p = self.core.active_http_port if self.core.is_running else self.storage.settings.http_port
        NetworkToolsDialog(socks_port=socks_p, http_port=http_p, parent=self).exec()

    def open_speed_test_dialog(self) -> None:
        http_p = self.core.active_http_port if self.core.is_running else self.storage.settings.http_port
        SpeedTestDialog(http_p, self).exec()

    def open_psiphon_dialog(self) -> None:
        dlg = PsiphonSettingsDialog(self.storage.settings.psiphon, self)
        if dlg.exec():
            self.storage.settings.psiphon = dlg.result_settings
            self.storage.save_settings()

    def open_subscriptions_dialog(self) -> None:
        proxy_p = self.core.active_http_port if self.core.is_running else None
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
            if self._conn_state == ConnState.CONNECTED:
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

    def check_app_updates_silent(self) -> None:
        def _on_checked(info: UpdateInfo | None) -> None:
            if info and info.has_update:
                self._latest_update_info = info
                if find_cached_update_asset(info) is not None:
                    msg = self._t("update_banner_cached_msg").format(version=info.latest_version)
                    self.update_banner.show_update(msg, self._t("btn_install_now"))
                else:
                    msg = self._t("update_banner_msg").format(version=info.latest_version)
                    self.update_banner.show_update(msg, self._t("btn_update_now"))

        self.run_bg(check_app_update, on_ok=_on_checked, on_err=lambda _e: None)

    def open_app_update_dialog(self) -> None:
        AppUpdateDialog(self._latest_update_info, self).exec()

    def open_settings_dialog(self) -> None:
        dlg = SettingsDialog(self.storage, self)
        if dlg.exec():
            self.apply_theme_and_language()
            if self._conn_state == ConnState.CONNECTED:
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
        self._watchdog.stop()
        self.detach_all_workers()
        self.disconnect_core(sync=True)
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if not self._force_quit and self.storage.settings.minimize_to_tray and self.tray and self.tray.isVisible():
            self.hide()
            event.ignore()
            return
        self._watchdog.stop()
        self.detach_all_workers()
        self.disconnect_core(sync=True)
        event.accept()
