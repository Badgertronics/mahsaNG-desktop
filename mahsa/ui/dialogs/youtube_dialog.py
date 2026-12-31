"""YouTube Direct / ServerLess TLS Fragment Config Generator Dialog."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from mahsa.constants import ISP_PRESETS
from mahsa.i18n import tr_help
from mahsa.models import ServerProfile
from mahsa.services.youtube_service import build_youtube_serverless_profile
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help


class YouTubeConfigDialog(QDialog):
    def __init__(self, *, isp: str = "mci", socks_port: int = 10808, http_port: int = 10809, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add YouTube Direct / ServerLess TLS Fragment Config")
        self.resize(480, 380)
        self.socks_port = socks_port
        self.http_port = http_port
        self.result_server: ServerProfile | None = None

        root = QVBoxLayout(self)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        hdr = QHBoxLayout()
        info = QLabel(
            "Connects to YouTube, Google, and X/Twitter without any remote VPN server using "
            "Mahsa Xray-core TLS Fragment + DoH (ServerLess)."
        )
        info.setWordWrap(True)
        hdr.addWidget(info, 1)
        hdr.addWidget(HelpBadge(tr_help("youtube", lang), self))
        root.addLayout(hdr)

        form = QFormLayout()
        self.ed_remarks = QLineEdit("YouTube Direct (ServerLess)")
        self.cb_mode = QComboBox()
        self.cb_mode.addItem("Xray ServerLess TLS Fragment (Recommended)", "xray_serverless")
        self.cb_mode.addItem("Local HTTPS Fragmentor Proxy (:4500)", "https_fragmentor")

        self.cb_isp = QComboBox()
        for code, data in ISP_PRESETS.items():
            self.cb_isp.addItem(str(data["name"]), code)
        idx = self.cb_isp.findData(isp)
        if idx >= 0:
            self.cb_isp.setCurrentIndex(idx)
        self.cb_isp.currentIndexChanged.connect(self._load_isp)

        self.ed_clean_ip = QLineEdit()
        self.ed_doh = QLineEdit()
        self.ed_packets = QLineEdit()
        self.ed_length = QLineEdit()
        self.ed_interval = QLineEdit()

        form.addRow("Config Name:", self.ed_remarks)
        form.addRow("Engine Mode:", with_help(self.cb_mode, tr_help("opt_yt_mode", lang), self))
        form.addRow("ISP Preset:", with_help(self.cb_isp, tr_help("opt_set_isp", lang), self))
        form.addRow("Clean Cloudflare IP:", with_help(self.ed_clean_ip, tr_help("opt_yt_cleanip", lang), self))
        form.addRow("DoH Server URL:", with_help(self.ed_doh, tr_help("opt_yt_doh", lang), self))
        form.addRow("Fragment Packets:", with_help(self.ed_packets, tr_help("opt_frag_packets", lang), self))
        form.addRow("Fragment Length:", with_help(self.ed_length, tr_help("opt_frag_length", lang), self))
        form.addRow("Fragment Interval (ms):", with_help(self.ed_interval, tr_help("opt_frag_interval", lang), self))
        root.addLayout(form)

        self._load_isp()

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _load_isp(self) -> None:
        code = str(self.cb_isp.currentData() or "mci")
        preset = ISP_PRESETS.get(code, ISP_PRESETS["other"])
        self.ed_clean_ip.setText(str(preset["clean_ip"]))
        self.ed_doh.setText(str(preset["doh"]))
        self.ed_packets.setText(str(preset["packets"]))
        self.ed_length.setText(str(preset["length"]))
        self.ed_interval.setText(str(preset["interval"]))

    def _on_ok(self) -> None:
        self.result_server = build_youtube_serverless_profile(
            remarks=self.ed_remarks.text().strip() or "YouTube Direct (ServerLess)",
            isp=str(self.cb_isp.currentData() or "mci"),
            clean_ip=self.ed_clean_ip.text().strip(),
            doh_url=self.ed_doh.text().strip(),
            packets=self.ed_packets.text().strip(),
            length=self.ed_length.text().strip(),
            interval=self.ed_interval.text().strip(),
            socks_port=self.socks_port,
            http_port=self.http_port,
            mode=str(self.cb_mode.currentData()),
        )
        self.accept()
