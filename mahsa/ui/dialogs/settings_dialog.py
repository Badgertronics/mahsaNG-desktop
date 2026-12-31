"""Full Application Settings Dialog (matching pref_settings.xml + Desktop options)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mahsa.constants import ConnectionMode, ISP_PRESETS, LOG_LEVELS
from mahsa.i18n import tr_help
from mahsa.storage import StorageManager
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help


class SettingsDialog(QDialog):
    def __init__(self, storage: StorageManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.setWindowTitle("Settings")
        self.resize(540, 480)
        s = storage.settings

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("settings", s.language), self))
        root.addLayout(hdr)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- General & UI ----
        w_gen = QWidget()
        fg = QFormLayout(w_gen)
        self.cb_lang = QComboBox()
        self.cb_lang.addItem("English (LTR)", "en")
        self.cb_lang.addItem("فارسی (Persian RTL)", "fa")
        self.cb_lang.addItem("简体中文 (Chinese)", "zh")
        lidx = self.cb_lang.findData(s.language)
        self.cb_lang.setCurrentIndex(lidx if lidx >= 0 else 0)

        self.cb_theme = QComboBox()
        self.cb_theme.addItem("Dark", "dark")
        self.cb_theme.addItem("Light", "light")
        self.cb_theme.setCurrentIndex(1 if s.theme == "light" else 0)

        self.cb_mode = QComboBox()
        self.cb_mode.addItem("System Proxy", ConnectionMode.SYSTEM_PROXY.value)
        self.cb_mode.addItem("TUN / VPN Mode", ConnectionMode.TUN_VPN.value)
        self.cb_mode.addItem("Proxy Only", ConnectionMode.PROXY_ONLY.value)
        midx = self.cb_mode.findData(s.connection_mode)
        if midx >= 0:
            self.cb_mode.setCurrentIndex(midx)

        self.cb_isp = QComboBox()
        for code, data in ISP_PRESETS.items():
            self.cb_isp.addItem(str(data["name"]), code)
        iidx = self.cb_isp.findData(s.isp)
        if iidx >= 0:
            self.cb_isp.setCurrentIndex(iidx)

        self.chk_confirm_rm = QCheckBox("Confirm before deleting configs")
        self.chk_confirm_rm.setChecked(s.confirm_remove)
        self.chk_tray = QCheckBox("Minimize to System Tray on close")
        self.chk_tray.setChecked(s.minimize_to_tray)
        self.chk_autoconn = QCheckBox("Auto-connect on launch")
        self.chk_autoconn.setChecked(s.auto_connect_on_start)
        self.chk_auto_update = QCheckBox("Automatically check for GitHub app updates on startup")
        self.chk_auto_update.setChecked(s.auto_check_updates)

        lang = s.language
        fg.addRow("Language:", with_help(self.cb_lang, tr_help("opt_set_lang", lang), self))
        fg.addRow("Theme:", with_help(self.cb_theme, tr_help("opt_set_theme", lang), self))
        fg.addRow("Connection Mode:", with_help(self.cb_mode, tr_help("opt_set_mode", lang), self))
        fg.addRow("ISP Profile:", with_help(self.cb_isp, tr_help("opt_set_isp", lang), self))
        fg.addRow("", with_help(self.chk_confirm_rm, tr_help("opt_set_confirm", lang), self))
        fg.addRow("", with_help(self.chk_tray, tr_help("opt_set_tray", lang), self))
        fg.addRow("", with_help(self.chk_autoconn, tr_help("opt_set_autoconn", lang), self))
        fg.addRow("", with_help(self.chk_auto_update, tr_help("opt_set_autoupdate", lang), self))
        tabs.addTab(w_gen, "General & UI")

        # ---- Proxy & Core ----
        w_core = QWidget()
        fc = QFormLayout(w_core)
        self.sp_socks = QSpinBox()
        self.sp_socks.setRange(1024, 65535)
        self.sp_socks.setValue(int(s.socks_port))
        self.sp_http = QSpinBox()
        self.sp_http.setRange(1024, 65535)
        self.sp_http.setValue(int(s.http_port))
        self.chk_lan = QCheckBox("Allow LAN / Proxy Sharing (listen 0.0.0.0)")
        self.chk_lan.setChecked(s.proxy_sharing)
        self.chk_sniff = QCheckBox("Enable Traffic Sniffing (http, tls, quic)")
        self.chk_sniff.setChecked(s.sniffing_enabled)
        self.chk_speed = QCheckBox("Enable Real-Time Speed & Stats")
        self.chk_speed.setChecked(s.speed_enabled)
        self.chk_insecure = QCheckBox("Allow Insecure TLS by default (MahsaNG default)")
        self.chk_insecure.setChecked(s.allow_insecure)
        self.chk_ipv6 = QCheckBox("Prefer IPv6")
        self.chk_ipv6.setChecked(s.prefer_ipv6)
        self.cb_log = QComboBox()
        self.cb_log.addItems(LOG_LEVELS)
        self.cb_log.setCurrentText(s.log_level)

        xray_row = QHBoxLayout()
        self.ed_xray = QLineEdit(s.custom_xray_path)
        self.ed_xray.setPlaceholderText("Auto-detect Mahsa Xray-core binary")
        btn_xb = QPushButton("Browse")
        btn_xb.clicked.connect(self._browse_xray)
        xray_row.addWidget(self.ed_xray, 1)
        xray_row.addWidget(btn_xb)
        xray_row.addWidget(HelpBadge(tr_help("opt_set_xray", lang), self, size=16))

        fc.addRow("SOCKS5 Port:", with_help(self.sp_socks, tr_help("opt_set_socks", lang), self))
        fc.addRow("HTTP Port:", with_help(self.sp_http, tr_help("opt_set_http", lang), self))
        fc.addRow("", with_help(self.chk_lan, tr_help("opt_set_lan", lang), self))
        fc.addRow("", with_help(self.chk_sniff, tr_help("opt_set_sniff", lang), self))
        fc.addRow("", with_help(self.chk_speed, tr_help("opt_set_speed", lang), self))
        fc.addRow("", with_help(self.chk_insecure, tr_help("opt_set_insecure", lang), self))
        fc.addRow("", with_help(self.chk_ipv6, tr_help("opt_set_ipv6", lang), self))
        fc.addRow("Core Log Level:", with_help(self.cb_log, tr_help("opt_set_loglevel", lang), self))
        fc.addRow("Custom Xray Path:", xray_row)
        tabs.addTab(w_core, "Proxy & Core")

        # ---- DNS & DoH ----
        w_dns = QWidget()
        fd = QFormLayout(w_dns)
        self.chk_local_dns = QCheckBox("Enable Local DNS Inbound")
        self.chk_local_dns.setChecked(s.local_dns_enabled)
        self.chk_fake_dns = QCheckBox("Enable FakeDNS")
        self.chk_fake_dns.setChecked(s.fake_dns_enabled)
        self.sp_dns_port = QSpinBox()
        self.sp_dns_port.setRange(1024, 65535)
        self.sp_dns_port.setValue(int(s.local_dns_port))
        self.ed_remote_dns = QLineEdit(s.remote_dns)
        self.ed_domestic_dns = QLineEdit(s.domestic_dns)
        self.ed_vpn_dns = QLineEdit(s.vpn_dns)
        self.ed_remote_cfg = QLineEdit(s.remote_config_url)
        self.ed_remote_cfg.setPlaceholderText("Optional custom Mahsa-compatible remote config URL")

        fd.addRow("", with_help(self.chk_local_dns, tr_help("opt_set_localdns", lang), self))
        fd.addRow("", with_help(self.chk_fake_dns, tr_help("opt_set_fakedns", lang), self))
        fd.addRow("Local DNS Port:", with_help(self.sp_dns_port, tr_help("opt_set_dnsport", lang), self))
        fd.addRow("Remote DNS / DoH:", with_help(self.ed_remote_dns, tr_help("opt_set_remotedns", lang), self))
        fd.addRow("Domestic DNS:", with_help(self.ed_domestic_dns, tr_help("opt_set_domdns", lang), self))
        fd.addRow("VPN DNS:", with_help(self.ed_vpn_dns, tr_help("opt_set_vpndns", lang), self))
        fd.addRow("Custom Remote Endpoint:", with_help(self.ed_remote_cfg, tr_help("opt_set_remotecfg", lang), self))
        tabs.addTab(w_dns, "DNS & DoH")

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _browse_xray(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Xray-core Binary")
        if path:
            self.ed_xray.setText(path)

    def _on_save(self) -> None:
        s = self.storage.settings
        s.language = str(self.cb_lang.currentData())
        s.theme = str(self.cb_theme.currentData())
        s.connection_mode = str(self.cb_mode.currentData())
        s.isp = str(self.cb_isp.currentData())
        s.confirm_remove = self.chk_confirm_rm.isChecked()
        s.minimize_to_tray = self.chk_tray.isChecked()
        s.auto_connect_on_start = self.chk_autoconn.isChecked()
        s.auto_check_updates = self.chk_auto_update.isChecked()

        s.socks_port = self.sp_socks.value()
        s.http_port = self.sp_http.value()
        s.proxy_sharing = self.chk_lan.isChecked()
        s.sniffing_enabled = self.chk_sniff.isChecked()
        s.speed_enabled = self.chk_speed.isChecked()
        s.allow_insecure = self.chk_insecure.isChecked()
        s.prefer_ipv6 = self.chk_ipv6.isChecked()
        s.log_level = self.cb_log.currentText()
        s.custom_xray_path = self.ed_xray.text().strip()

        s.local_dns_enabled = self.chk_local_dns.isChecked()
        s.fake_dns_enabled = self.chk_fake_dns.isChecked()
        s.local_dns_port = self.sp_dns_port.value()
        s.remote_dns = self.ed_remote_dns.text().strip()
        s.domestic_dns = self.ed_domestic_dns.text().strip()
        s.vpn_dns = self.ed_vpn_dns.text().strip()
        s.remote_config_url = self.ed_remote_cfg.text().strip()
        self.storage.save_settings()
        self.accept()
