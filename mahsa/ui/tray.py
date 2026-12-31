"""System Tray icon with quick Connect/Disconnect, Mode switching, and clean quit."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from mahsa.constants import ConnectionMode
from mahsa.i18n import tr


class MahsaTrayIcon(QSystemTrayIcon):
    def __init__(self, main_window, icon_path: Path | None = None) -> None:
        icon = QIcon(str(icon_path)) if icon_path and icon_path.exists() else main_window.windowIcon()
        super().__init__(icon, main_window)
        self.main_window = main_window
        self._lang = getattr(getattr(getattr(main_window, "storage", None), "settings", None), "language", "en")
        self._connected = False
        self._server_name = ""
        self.setToolTip(tr("tray_disconnected", self._lang))

        self.menu = QMenu()
        self.act_show = QAction("Show / Hide Window", self.menu)
        self.act_show.triggered.connect(self.main_window.toggle_window_visibility)

        self.act_toggle_conn = QAction("Connect", self.menu)
        self.act_toggle_conn.triggered.connect(self.main_window.toggle_connection)

        self.mode_menu = QMenu("Connection Mode", self.menu)
        self.act_mode_sys = QAction("System Proxy", self.mode_menu)
        self.act_mode_tun = QAction("TUN / VPN Mode", self.mode_menu)
        self.act_mode_proxy = QAction("Proxy Only", self.mode_menu)
        self.act_mode_sys.triggered.connect(lambda: self.main_window.set_connection_mode(ConnectionMode.SYSTEM_PROXY.value))
        self.act_mode_tun.triggered.connect(lambda: self.main_window.set_connection_mode(ConnectionMode.TUN_VPN.value))
        self.act_mode_proxy.triggered.connect(lambda: self.main_window.set_connection_mode(ConnectionMode.PROXY_ONLY.value))
        self.mode_menu.addAction(self.act_mode_sys)
        self.mode_menu.addAction(self.act_mode_tun)
        self.mode_menu.addAction(self.act_mode_proxy)

        self.act_quit = QAction("Quit MahsaNG", self.menu)
        self.act_quit.triggered.connect(self.main_window.quit_app)

        self.menu.addAction(self.act_show)
        self.menu.addAction(self.act_toggle_conn)
        self.menu.addMenu(self.mode_menu)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)
        self.apply_language(self._lang)

    def apply_language(self, lang: str) -> None:
        self._lang = lang
        self.act_show.setText(tr("tray_show_hide", lang))
        self.mode_menu.setTitle(tr("tray_conn_mode", lang))
        self.act_mode_sys.setText(tr("mode_system_proxy", lang))
        self.act_mode_tun.setText(tr("mode_tun_vpn", lang))
        self.act_mode_proxy.setText(tr("mode_proxy_only", lang))
        self.act_quit.setText(tr("tray_quit", lang))
        self.update_state(self._connected, self._server_name)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.main_window.toggle_window_visibility()

    def update_state(self, connected: bool, server_name: str = "") -> None:
        self._connected = connected
        self._server_name = server_name
        if connected:
            self.act_toggle_conn.setText(tr("btn_disconnect", self._lang))
            self.setToolTip(tr("tray_connected", self._lang).format(name=server_name))
        else:
            self.act_toggle_conn.setText(tr("btn_connect", self._lang))
            self.setToolTip(tr("tray_disconnected", self._lang))
