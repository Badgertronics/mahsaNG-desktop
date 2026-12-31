"""MahsaNG Fragment, Fake Host, Mux, and WARP Before/After Settings Dialog."""

from __future__ import annotations

import copy

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
)

from mahsa.constants import FragmentMode, ISP_PRESETS, XUDP_QUIC_MODES
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.models import FragmentSettings
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help


class FragmentSettingsDialog(QDialog):
    def __init__(self, current: FragmentSettings, *, title: str = "", parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(title or tr("dlg_fragment_title", lang))
        self.resize(480, 560)
        self.result_settings = copy.deepcopy(current)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("fragment", lang), self))
        root.addLayout(hdr)

        # ---- Fragmentation ----
        grp_frag = QGroupBox(tr("grp_frag", lang))
        ff = QFormLayout(grp_frag)

        self.cb_isp_preset = QComboBox()
        self.cb_isp_preset.addItem("— Apply ISP Preset —", "")
        for code, data in ISP_PRESETS.items():
            self.cb_isp_preset.addItem(str(data["name"]), code)
        self.cb_isp_preset.currentIndexChanged.connect(self._apply_isp_preset)

        self.cb_mode = QComboBox()
        self.cb_mode.addItem("OFF", FragmentMode.OFF.value)
        self.cb_mode.addItem("ON for TLS", FragmentMode.TLS.value)
        self.cb_mode.addItem("ON for non-TLS", FragmentMode.NON_TLS.value)
        self.cb_mode.addItem("ON for Generic (All)", FragmentMode.GENERIC.value)
        idx = self.cb_mode.findData(current.mode)
        if idx >= 0:
            self.cb_mode.setCurrentIndex(idx)

        self.ed_packets = QLineEdit(current.packets)
        self.ed_packets.setPlaceholderText("tlshello or 1-3")
        self.ed_length = QLineEdit(current.length)
        self.ed_length.setPlaceholderText("10-20")
        self.ed_interval = QLineEdit(current.interval)
        self.ed_interval.setPlaceholderText("10-20 (ms)")
        self.ed_max_split = QLineEdit(current.max_split)
        self.ed_max_split.setPlaceholderText("Optional batch/maxSplit")

        ff.addRow("ISP Preset:", with_help(self.cb_isp_preset, tr_help("opt_frag_isp", lang), self))
        ff.addRow("Fragment Mode:", with_help(self.cb_mode, tr_help("opt_frag_mode", lang), self))
        ff.addRow("Packets:", with_help(self.ed_packets, tr_help("opt_frag_packets", lang), self))
        ff.addRow("Length (bytes):", with_help(self.ed_length, tr_help("opt_frag_length", lang), self))
        ff.addRow("Interval (ms):", with_help(self.ed_interval, tr_help("opt_frag_interval", lang), self))
        ff.addRow("Max Split / Batch:", with_help(self.ed_max_split, tr_help("opt_frag_maxsplit", lang), self))
        root.addWidget(grp_frag)

        # ---- Fake Host ----
        grp_fake = QGroupBox(tr("grp_fake_host", lang))
        fh = QFormLayout(grp_fake)
        self.chk_fake_host = QCheckBox("Enable Fake Host Override (supports {rand}.domain or *.domain)")
        self.chk_fake_host.setChecked(current.fake_host_enabled)
        self.ed_fake_host = QLineEdit(current.fake_host)
        self.ed_fake_host.setPlaceholderText("cloudflare.com or {rand}.example.com")
        fh.addRow("", with_help(self.chk_fake_host, tr_help("opt_frag_fakehost", lang), self))
        fh.addRow("Fake Host:", with_help(self.ed_fake_host, tr_help("opt_frag_fakehost", lang), self))
        root.addWidget(grp_fake)

        # ---- Mux ----
        grp_mux = QGroupBox(tr("grp_mux", lang))
        fm = QFormLayout(grp_mux)
        self.chk_mux = QCheckBox("Enable Mux")
        self.chk_mux.setChecked(current.mux_enabled)
        self.sp_mux_conc = QSpinBox()
        self.sp_mux_conc.setRange(1, 1024)
        self.sp_mux_conc.setValue(int(current.mux_concurrency or 8))
        self.sp_xudp_conc = QSpinBox()
        self.sp_xudp_conc.setRange(1, 1024)
        self.sp_xudp_conc.setValue(int(current.xudp_concurrency or 8))
        self.cb_xudp_quic = QComboBox()
        self.cb_xudp_quic.addItems(XUDP_QUIC_MODES)
        self.cb_xudp_quic.setCurrentText(current.xudp_proxy_udp443 or "reject")
        fm.addRow("", with_help(self.chk_mux, tr_help("opt_frag_mux", lang), self))
        fm.addRow("Concurrency:", with_help(self.sp_mux_conc, tr_help("opt_frag_mux", lang), self))
        fm.addRow("XUDP Concurrency:", with_help(self.sp_xudp_conc, tr_help("opt_frag_mux", lang), self))
        fm.addRow("XUDP Proxy UDP/443:", with_help(self.cb_xudp_quic, tr_help("opt_frag_mux", lang), self))
        root.addWidget(grp_mux)

        # ---- WARP Chaining ----
        grp_warp = QGroupBox(tr("grp_warp_chain", lang))
        fw = QVBoxLayout(grp_warp)
        self.chk_warp_before = QCheckBox("WARP Before (Connect to Proxy through Internal WARP)")
        self.chk_warp_before.setChecked(current.warp_before)
        self.chk_warp_after = QCheckBox("WARP After (Exit to Internet through Internal WARP)")
        self.chk_warp_after.setChecked(current.warp_after)
        self.chk_warp_before.toggled.connect(lambda c: self.chk_warp_after.setChecked(False) if c else None)
        self.chk_warp_after.toggled.connect(lambda c: self.chk_warp_before.setChecked(False) if c else None)
        fw.addWidget(with_help(self.chk_warp_before, tr_help("opt_frag_warp_before", lang), self))
        fw.addWidget(with_help(self.chk_warp_after, tr_help("opt_frag_warp_after", lang), self))
        root.addWidget(grp_warp)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(btns, lang)
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _apply_isp_preset(self) -> None:
        code = self.cb_isp_preset.currentData()
        if not code or code not in ISP_PRESETS:
            return
        preset = ISP_PRESETS[code]
        self.cb_mode.setCurrentIndex(1)  # ON for TLS
        self.ed_packets.setText(str(preset["packets"]))
        self.ed_length.setText(str(preset["length"]))
        self.ed_interval.setText(str(preset["interval"]))

    def _on_save(self) -> None:
        self.result_settings = FragmentSettings(
            mode=str(self.cb_mode.currentData()),
            packets=self.ed_packets.text().strip() or "tlshello",
            length=self.ed_length.text().strip() or "10-20",
            interval=self.ed_interval.text().strip() or "10-20",
            max_split=self.ed_max_split.text().strip(),
            fake_host_enabled=self.chk_fake_host.isChecked(),
            fake_host=self.ed_fake_host.text().strip(),
            mux_enabled=self.chk_mux.isChecked(),
            mux_concurrency=self.sp_mux_conc.value(),
            xudp_concurrency=self.sp_xudp_conc.value(),
            xudp_proxy_udp443=self.cb_xudp_quic.currentText(),
            warp_before=self.chk_warp_before.isChecked(),
            warp_after=self.chk_warp_after.isChecked(),
        )
        self.accept()
