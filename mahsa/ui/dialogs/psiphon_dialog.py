"""Psiphon Settings Dialog (matching GFW_psiphonSettings_Activity.java)."""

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
    QVBoxLayout,
)

from mahsa.constants import PSIPHON_COUNTRIES, PSIPHON_PROTOCOLS
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.models import PsiphonSettings
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help


class PsiphonSettingsDialog(QDialog):
    def __init__(self, current: PsiphonSettings, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_psiphon_title", lang))
        self.resize(480, 440)
        self.result_settings = current

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("psiphon", lang), self))
        root.addLayout(hdr)
        form = QFormLayout()

        self.sp_socks = QSpinBox()
        self.sp_socks.setRange(1024, 65535)
        self.sp_socks.setValue(int(current.socks_port))
        self.sp_http = QSpinBox()
        self.sp_http.setRange(1024, 65535)
        self.sp_http.setValue(int(current.http_port))

        self.cb_country = QComboBox()
        for code, name, flag in PSIPHON_COUNTRIES:
            self.cb_country.addItem(f"{flag} {code} — {name}", code)
        idx = self.cb_country.findData(current.country_code)
        if idx >= 0:
            self.cb_country.setCurrentIndex(idx)

        self.cb_proto = QComboBox()
        self.cb_proto.addItems(PSIPHON_PROTOCOLS)
        self.cb_proto.setCurrentText(current.protocol)

        self.cb_aggr = QComboBox()
        self.cb_aggr.addItems(["OFF", "ON"])
        self.cb_aggr.setCurrentText(current.aggressive)

        self.chk_tls = QCheckBox("CDN TLS")
        self.chk_tls.setChecked(current.cdn_tls)
        self.chk_quic = QCheckBox("CDN QUIC")
        self.chk_quic.setChecked(current.cdn_quic)
        self.ed_cdn_ips = QLineEdit(current.cdn_ips)
        self.ed_cdn_sni = QLineEdit(current.cdn_sni)
        self.chk_skip_cert = QCheckBox("Skip Cert Verify")
        self.chk_skip_cert.setChecked(current.skip_cert_verify)
        self.chk_builtin = QCheckBox("Add built-in Psiphon configs")
        self.chk_builtin.setChecked(current.use_builtin_configs)

        bin_row = QHBoxLayout()
        self.ed_bin = QLineEdit(current.binary_path)
        self.ed_bin.setPlaceholderText("Optional path to psiphon-tunnel-core binary")
        btn_browse = QPushButton("Browse")
        btn_browse.clicked.connect(self._browse)
        bin_row.addWidget(self.ed_bin, 1)
        bin_row.addWidget(btn_browse)

        form.addRow("Psiphon SOCKS Port:", with_help(self.sp_socks, tr_help("opt_set_socks", lang), self))
        form.addRow("Psiphon HTTP Port:", with_help(self.sp_http, tr_help("opt_set_http", lang), self))
        form.addRow("Egress Region:", with_help(self.cb_country, tr_help("opt_psi_region", lang), self))
        form.addRow("Tunnel Protocol:", with_help(self.cb_proto, tr_help("opt_psi_proto", lang), self))
        form.addRow("Aggressive Mode:", with_help(self.cb_aggr, tr_help("opt_psi_proto", lang), self))
        form.addRow("", with_help(self.chk_tls, tr_help("opt_psi_cdn", lang), self))
        form.addRow("", with_help(self.chk_quic, tr_help("opt_psi_cdn", lang), self))
        form.addRow("CDN IPs:", with_help(self.ed_cdn_ips, tr_help("opt_psi_cdn", lang), self))
        form.addRow("CDN SNI:", with_help(self.ed_cdn_sni, tr_help("opt_psi_cdn", lang), self))
        form.addRow("", with_help(self.chk_skip_cert, tr_help("opt_set_insecure", lang), self))
        form.addRow("", self.chk_builtin)
        form.addRow("Binary Path:", bin_row)
        root.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(btns, lang)
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Psiphon Tunnel Binary")
        if path:
            self.ed_bin.setText(path)

    def _on_save(self) -> None:
        self.result_settings = PsiphonSettings(
            socks_port=self.sp_socks.value(),
            http_port=self.sp_http.value(),
            country_code=str(self.cb_country.currentData() or "Auto"),
            protocol=self.cb_proto.currentText(),
            aggressive=self.cb_aggr.currentText(),
            cdn_tls=self.chk_tls.isChecked(),
            cdn_quic=self.chk_quic.isChecked(),
            cdn_ips=self.ed_cdn_ips.text().strip(),
            cdn_sni=self.ed_cdn_sni.text().strip(),
            skip_cert_verify=self.chk_skip_cert.isChecked(),
            use_builtin_configs=self.chk_builtin.isChecked(),
            binary_path=self.ed_bin.text().strip(),
        )
        self.accept()
