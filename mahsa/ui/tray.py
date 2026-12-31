"""System Tray icon with quick Connect/Disconnect, Mode switching, and clean quit."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from mahsa.constants import ConnectionMode


class MahsaTrayIcon(QSystemTrayIcon):
    def __init__(self, main_window, icon_path: Path | None = None) -> None:
        icon = QIcon(str(icon_path)) if icon_path and icon_path.exists() else main_window.windowIcon()
        super().__init__(icon, main_window)
        self.main_window = main_window
        self.setToolTip("MahsaNG Desktop — Disconnected")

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

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.main_window.toggle_window_visibility()

    def update_state(self, connected: bool, server_name: str = "") -> None:
        if connected:
            self.act_toggle_conn.setText("Disconnect")
            self.setToolTip(f"MahsaNG Desktop — Connected: {server_name}")
        else:
            self.act_toggle_conn.setText("Connect")
            self.setToolTip("MahsaNG Desktop — Disconnected")
