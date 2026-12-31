"""Internal WARP Setup, Add WARP Config Generator, and Add MASQUE Config (Native Mahsa Xray-core P-256) Dialogs."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from mahsa.i18n import tr_help
from mahsa.models import ServerProfile, WarpProfile
from mahsa.parsers.uri_parser import export_uri, parse_uri
from mahsa.services.warp_service import (
    build_masque_profile,
    register_cloudflare_masque,
    register_cloudflare_warp,
    warp_to_server_profile,
)
from mahsa.ui.icons import get_icon
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class WarpDialog(QDialog, WorkerMixin):
    """Used for both 'Internal WARP Setup' and 'Add WARP Config'."""

    def __init__(self, warp: WarpProfile, *, mode: str = "add", http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.mode = mode
        self.http_proxy_port = http_proxy_port
        self.result_warp: WarpProfile | None = None
        self.result_server: ServerProfile | None = None

        self.setWindowTitle("Internal WARP Setup" if mode == "internal" else "Add WARP Config Generator")
        self.resize(520, 600)

        root = QVBoxLayout(self)
        top_btns = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.btn_gen = QPushButton(get_icon("warp", "#ffffff"), " Generate Free WARP Key")
        self.btn_gen.setObjectName("primaryBtn")
        self.btn_gen.clicked.connect(self._generate_warp)
        btn_paste = QPushButton(get_icon("copy", "#34d399"), " Paste URI")
        btn_paste.clicked.connect(self._paste_uri)
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self._clear_fields)
        top_btns.addWidget(self.spinner)
        top_btns.addWidget(self.btn_gen)
        top_btns.addWidget(btn_paste)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        top_btns.addWidget(HelpBadge(tr_help("warp", lang), self))
        top_btns.addWidget(btn_clear)
        root.addLayout(top_btns)

        self.lbl_status = QLabel("Generate a free Cloudflare WARP WireGuard profile with Mahsa Noise.")
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_status)

        form = QFormLayout()
        self.ed_remarks = QLineEdit(warp.remarks or "Mahsa WARP")
        self.ed_ip = QLineEdit(warp.ip or "162.159.192.1")
        self.sp_port = QSpinBox()
        self.sp_port.setRange(1, 65535)
        self.sp_port.setValue(int(warp.port or 2408))
        self.ed_pub = QLineEdit(warp.public_key)
        self.ed_priv = QLineEdit(warp.private_key)
        self.ed_psk = QLineEdit(warp.preshared_key)
        self.ed_local = QLineEdit(warp.local_address or "172.16.0.2/32")
        self.ed_reserved = QLineEdit(warp.reserved or "0,0,0")
        self.sp_mtu = QSpinBox()
        self.sp_mtu.setRange(576, 9000)
        self.sp_mtu.setValue(int(warp.mtu or 1280))
        self.sp_ka = QSpinBox()
        self.sp_ka.setRange(0, 600)
        self.sp_ka.setValue(int(warp.keepalive or 0))
        self.ed_wnoise = QLineEdit(warp.wnoise or "quic")
        self.ed_wnoisecount = QLineEdit(warp.wnoisecount or "15")
        self.ed_wnoisedelay = QLineEdit(warp.wnoisedelay or "1-2")
        self.ed_wpayloadsize = QLineEdit(warp.wpayloadsize or "5-10")

        form.addRow("Alias / Remarks:", self.ed_remarks)
        form.addRow("Clean Endpoint IP:", self.ed_ip)
        form.addRow("Port:", self.sp_port)
        form.addRow("Peer Public Key:", self.ed_pub)
        form.addRow("Private Key:", self.ed_priv)
        form.addRow("Preshared Key (opt):", self.ed_psk)
        form.addRow("Local Address:", self.ed_local)
        form.addRow("Reserved (b0,b1,b2):", self.ed_reserved)
        form.addRow("MTU:", self.sp_mtu)
        form.addRow("KeepAlive:", self.sp_ka)
        form.addRow("wnoise:", with_help(self.ed_wnoise, tr_help("opt_warp_noise", lang), self))
        form.addRow("wnoisecount:", with_help(self.ed_wnoisecount, tr_help("opt_warp_noise", lang), self))
        form.addRow("wnoisedelay:", with_help(self.ed_wnoisedelay, tr_help("opt_warp_noise", lang), self))
        form.addRow("wpayloadsize:", with_help(self.ed_wpayloadsize, tr_help("opt_warp_noise", lang), self))
        root.addLayout(form)

        bottom = QHBoxLayout()
        btn_export = QPushButton(get_icon("copy", "#34d399"), " Export URI")
        btn_export.clicked.connect(self._export_uri)
        btn_save = QPushButton("Save Internal WARP" if mode == "internal" else "Add WARP to Server List")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        bottom.addWidget(btn_export)
        bottom.addStretch(1)
        bottom.addWidget(btn_save)
        bottom.addWidget(btn_cancel)
        root.addLayout(bottom)

    def _collect_warp(self) -> WarpProfile:
        return WarpProfile(
            remarks=self.ed_remarks.text().strip() or "Mahsa WARP",
            ip=self.ed_ip.text().strip() or "162.159.192.1",
            port=self.sp_port.value(),
            public_key=self.ed_pub.text().strip(),
            private_key=self.ed_priv.text().strip(),
            preshared_key=self.ed_psk.text().strip(),
            local_address=self.ed_local.text().strip() or "172.16.0.2/32",
            reserved=self.ed_reserved.text().strip() or "0,0,0",
            mtu=self.sp_mtu.value(),
            keepalive=self.sp_ka.value(),
            wnoise=self.ed_wnoise.text().strip(),
            wnoisecount=self.ed_wnoisecount.text().strip(),
            wnoisedelay=self.ed_wnoisedelay.text().strip(),
            wpayloadsize=self.ed_wpayloadsize.text().strip(),
        )

    def _populate_from_warp(self, w: WarpProfile) -> None:
        self.ed_remarks.setText(w.remarks)
        self.ed_ip.setText(w.ip)
        self.sp_port.setValue(int(w.port or 2408))
        self.ed_pub.setText(w.public_key)
        self.ed_priv.setText(w.private_key)
        self.ed_psk.setText(w.preshared_key)
        self.ed_local.setText(w.local_address)
        self.ed_reserved.setText(w.reserved)
        self.sp_mtu.setValue(int(w.mtu or 1280))
        self.sp_ka.setValue(int(w.keepalive or 0))
        self.ed_wnoise.setText(w.wnoise)
        self.ed_wnoisecount.setText(w.wnoisecount)
        self.ed_wnoisedelay.setText(w.wnoisedelay)
        self.ed_wpayloadsize.setText(w.wpayloadsize)

    def _generate_warp(self) -> None:
        self.btn_gen.setEnabled(False)
        self.spinner.start()
        self.lbl_status.setText("Contacting Cloudflare WARP registration API...")
        self.run_bg(
            register_cloudflare_warp,
            clean_ip=self.ed_ip.text().strip() or "162.159.192.1",
            clean_port=self.sp_port.value(),
            remarks=self.ed_remarks.text().strip() or "Mahsa WARP",
            http_proxy_port=self.http_proxy_port,
            on_ok=self._on_gen_ok,
            on_err=self._on_gen_err,
        )

    def _on_gen_ok(self, w: WarpProfile) -> None:
        self.btn_gen.setEnabled(True)
        self.spinner.stop()
        self._populate_from_warp(w)
        self.lbl_status.setText("Successfully registered free Cloudflare WARP profile!")

    def _on_gen_err(self, err: str) -> None:
        self.btn_gen.setEnabled(True)
        self.spinner.stop()
        self.lbl_status.setText(f"WARP registration failed: {err}")

    def _paste_uri(self) -> None:
        txt = QApplication.clipboard().text().strip()
        prof = parse_uri(txt)
        if not prof or prof.protocol != "wireguard":
            QMessageBox.warning(self, "Invalid URI", "Clipboard does not contain a valid wireguard:// URI.")
            return
        self._populate_from_warp(
            WarpProfile(
                remarks=prof.remarks,
                ip=prof.address,
                port=prof.port,
                public_key=prof.public_key,
                private_key=prof.user_id,
                preshared_key=prof.preshared_key,
                local_address=prof.local_address,
                reserved=prof.reserved,
                mtu=prof.mtu,
                keepalive=prof.keepalive,
                wnoise=prof.wnoise or "quic",
                wnoisecount=prof.wnoisecount or "15",
                wnoisedelay=prof.wnoisedelay or "1-2",
                wpayloadsize=prof.wpayloadsize or "5-10",
            )
        )

    def _clear_fields(self) -> None:
        self.ed_priv.clear()
        self.ed_psk.clear()
        self.ed_reserved.setText("0,0,0")

    def _export_uri(self) -> None:
        uri = export_uri(warp_to_server_profile(self._collect_warp()))
        QApplication.clipboard().setText(uri)
        QMessageBox.information(self, "Exported", "WARP wireguard:// URI copied to clipboard.")

    def _on_save(self) -> None:
        w = self._collect_warp()
        self.result_warp = w
        self.result_server = warp_to_server_profile(w)
        self.accept()

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)


class MasqueDialog(QDialog, WorkerMixin):
    def __init__(self, *, http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.http_proxy_port = http_proxy_port
        self.setWindowTitle("Add MASQUE Relay Config (Native Mahsa Xray-core)")
        self.resize(500, 520)
        self.result_server: ServerProfile | None = None

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.btn_gen = QPushButton(get_icon("masque", "#ffffff"), " Generate Free Cloudflare MASQUE Key")
        self.btn_gen.setObjectName("primaryBtn")
        self.btn_gen.clicked.connect(self._generate_masque)
        top.addWidget(self.spinner)
        top.addWidget(self.btn_gen, 1)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        top.addWidget(HelpBadge(tr_help("masque", lang), self))
        root.addLayout(top)

        self.lbl_status = QLabel("Runs natively inside Mahsa Xray-core (no external usque binary required).")
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_status)

        form = QFormLayout()
        self.ed_remarks = QLineEdit("Mahsa MASQUE")
        self.ed_endpoint = QLineEdit("162.159.198.1")
        self.sp_port = QSpinBox()
        self.sp_port.setRange(1, 65535)
        self.sp_port.setValue(443)
        self.cb_transport = QComboBox()
        self.cb_transport.addItems(["h3", "h2"])
        self.ed_local = QLineEdit("172.16.0.2/32")
        self.ed_sni = QLineEdit("consumer-masque.cloudflareclient.com")
        self.ed_dns = QLineEdit("1.1.1.1")
        self.sp_mtu = QSpinBox()
        self.sp_mtu.setRange(576, 9000)
        self.sp_mtu.setValue(1280)
        self.ed_priv_pem = QPlainTextEdit()
        self.ed_priv_pem.setPlaceholderText("Auto-generated ECDSA P-256 PKCS#8 PEM if left blank")
        self.ed_priv_pem.setMaximumHeight(75)
        self.ed_wnoise = QLineEdit("quic")
        self.ed_wnoisecount = QLineEdit("10")
        self.ed_wpayloadsize = QLineEdit("5-10")
        self.chk_insecure = QCheckBox("Allow Insecure")

        form.addRow("Remarks:", self.ed_remarks)
        form.addRow("Endpoint IP:", self.ed_endpoint)
        form.addRow("Port:", self.sp_port)
        form.addRow("Transport:", self.cb_transport)
        form.addRow("Local Address:", self.ed_local)
        form.addRow("SNI:", self.ed_sni)
        form.addRow("Remote DNS:", self.ed_dns)
        form.addRow("MTU:", self.sp_mtu)
        form.addRow("P-256 Private Key:", self.ed_priv_pem)
        form.addRow("wnoise:", self.ed_wnoise)
        form.addRow("wnoisecount:", self.ed_wnoisecount)
        form.addRow("wpayloadsize:", self.ed_wpayloadsize)
        form.addRow("", self.chk_insecure)
        root.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _generate_masque(self) -> None:
        self.btn_gen.setEnabled(False)
        self.spinner.start()
        self.lbl_status.setText("Generating ECDSA P-256 key & registering Cloudflare MASQUE...")
        self.run_bg(
            register_cloudflare_masque,
            remarks=self.ed_remarks.text().strip() or "Mahsa MASQUE",
            endpoint=self.ed_endpoint.text().strip() or "162.159.198.1",
            port=self.sp_port.value(),
            transport=self.cb_transport.currentText(),
            http_proxy_port=self.http_proxy_port,
            on_ok=self._on_gen_ok,
            on_err=self._on_gen_err,
        )

    def _on_gen_ok(self, prof: ServerProfile) -> None:
        self.btn_gen.setEnabled(True)
        self.spinner.stop()
        self.ed_priv_pem.setPlainText(prof.user_id)
        self.ed_local.setText(prof.local_address)
        self.lbl_status.setText("Cloudflare MASQUE P-256 identity ready!")

    def _on_gen_err(self, err: str) -> None:
        self.btn_gen.setEnabled(True)
        self.spinner.stop()
        self.lbl_status.setText(f"Generation failed: {err}")

    def _on_ok(self) -> None:
        self.result_server = build_masque_profile(
            remarks=self.ed_remarks.text().strip() or "Mahsa MASQUE",
            endpoint=self.ed_endpoint.text().strip(),
            port=self.sp_port.value(),
            transport=self.cb_transport.currentText(),
            sni=self.ed_sni.text().strip(),
            dns=self.ed_dns.text().strip(),
            mtu=self.sp_mtu.value(),
            allow_insecure=self.chk_insecure.isChecked(),
            wnoise=self.ed_wnoise.text().strip(),
            wnoisecount=self.ed_wnoisecount.text().strip(),
            wpayloadsize=self.ed_wpayloadsize.text().strip(),
            private_key_pem=self.ed_priv_pem.toPlainText().strip(),
            local_address=self.ed_local.text().strip() or "172.16.0.2/32",
        )
        self.accept()

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)
