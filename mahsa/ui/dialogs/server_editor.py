"""Dynamic protocol-specific Server Config Editor covering all 17 MahsaNG config types."""

from __future__ import annotations

import copy
import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mahsa.constants import (
    ALPN_PRESETS,
    GRPC_MODES,
    HEADER_TYPES_KCP_QUIC,
    HEADER_TYPES_TCP,
    NETWORKS,
    PSIPHON_COUNTRIES,
    PSIPHON_PROTOCOLS,
    ProtocolType,
    SS_METHODS,
    STREAM_SECURITIES,
    UTLS_FINGERPRINTS,
    VMESS_SECURITIES,
    XHTTP_MODES,
    XTLS_FLOWS,
)
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.models import ServerProfile
from mahsa.ui.widgets.modern_controls import HelpBadge


class ServerEditorDialog(QDialog):
    def __init__(
        self,
        profile: ServerProfile | None = None,
        *,
        protocol: ProtocolType | None = None,
        all_servers: list[ServerProfile] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.profile = copy.deepcopy(profile) if profile else ServerProfile(
            protocol=(protocol or ProtocolType.VLESS).value,
            remarks=f"New {(protocol or ProtocolType.VLESS).label}",
        )
        self.all_servers = all_servers or []
        proto = self.profile.protocol_enum
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_server_editor_title", lang).format(proto=proto.label))
        self.resize(560, 620)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("server_editor", lang), self))
        root.addLayout(hdr)
        self.extra_widgets: dict[str, QWidget] = {}

        if proto == ProtocolType.CUSTOM:
            self._build_custom_ui(root)
        elif proto == ProtocolType.CHAIN:
            self._build_chain_ui(root)
        else:
            self._build_standard_ui(root, proto)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(buttons, lang)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_custom_ui(self, root: QVBoxLayout) -> None:
        form = QFormLayout()
        self.ed_remarks = QLineEdit(self.profile.remarks)
        form.addRow("Remarks:", self.ed_remarks)
        root.addLayout(form)
        root.addWidget(QLabel("Full Xray-core JSON Configuration:"))
        self.ed_json = QPlainTextEdit(self.profile.raw_json or "{\n  \"inbounds\": [],\n  \"outbounds\": []\n}")
        root.addWidget(self.ed_json, 1)

    def _build_chain_ui(self, root: QVBoxLayout) -> None:
        form = QFormLayout()
        self.ed_remarks = QLineEdit(self.profile.remarks)
        form.addRow("Chain Name:", self.ed_remarks)
        root.addLayout(form)

        root.addWidget(QLabel("Select & order hop servers (Hop 1 -> Hop 2 -> ... -> Exit):"))
        self.chain_list = QListWidget()
        for srv in self.all_servers:
            if srv.id == self.profile.id or srv.protocol == ProtocolType.CHAIN.value:
                continue
            item = QListWidgetItem(f"[{srv.protocol_enum.label}] {srv.remarks} ({srv.endpoint_display()})")
            item.setData(256, srv.id)
            item.setCheckState(Qt.CheckState.Checked if srv.id in self.profile.chain_ids else Qt.CheckState.Unchecked)
            self.chain_list.addItem(item)
        root.addWidget(self.chain_list, 1)

    def _build_standard_ui(self, root: QVBoxLayout, proto: ProtocolType) -> None:
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- Tab 1: Basic ----
        basic_scroll = QScrollArea()
        basic_scroll.setWidgetResizable(True)
        basic_w = QWidget()
        form = QFormLayout(basic_w)
        basic_scroll.setWidget(basic_w)
        tabs.addTab(basic_scroll, "Basic")

        self.ed_remarks = QLineEdit(self.profile.remarks)
        self.ed_address = QLineEdit(self.profile.address)
        self.sp_port = QSpinBox()
        self.sp_port.setRange(1, 65535)
        self.sp_port.setValue(int(self.profile.port or 443))

        form.addRow("Remarks:", self.ed_remarks)
        form.addRow("Address / Host:", self.ed_address)
        form.addRow("Port:", self.sp_port)

        self.ed_user_id = QLineEdit(self.profile.user_id)
        self.ed_password = QLineEdit(self.profile.password)
        self.ed_username = QLineEdit(self.profile.username)
        self.sp_alter_id = QSpinBox()
        self.sp_alter_id.setRange(0, 65535)
        self.sp_alter_id.setValue(int(self.profile.alter_id or 0))
        self.cb_security = QComboBox()
        self.cb_security.setEditable(True)
        self.ed_encryption = QLineEdit(self.profile.encryption or "none")
        self.cb_flow = QComboBox()
        self.cb_flow.setEditable(True)
        self.cb_flow.addItems(XTLS_FLOWS)
        self.cb_flow.setCurrentText(self.profile.flow)

        if proto == ProtocolType.VMESS:
            self.cb_security.addItems(VMESS_SECURITIES)
            self.cb_security.setCurrentText(self.profile.security or "auto")
            form.addRow("UUID:", self.ed_user_id)
            form.addRow("Alter ID:", self.sp_alter_id)
            form.addRow("Security:", self.cb_security)
        elif proto in (ProtocolType.VLESS, ProtocolType.MVLESS):
            form.addRow("UUID:", self.ed_user_id)
            form.addRow("Encryption:", self.ed_encryption)
            form.addRow("Flow:", self.cb_flow)
        elif proto == ProtocolType.TROJAN:
            form.addRow("Password:", self.ed_password)
            form.addRow("Flow:", self.cb_flow)
        elif proto == ProtocolType.SHADOWSOCKS:
            self.cb_security.addItems(SS_METHODS)
            self.cb_security.setCurrentText(self.profile.security or "aes-256-gcm")
            form.addRow("Method:", self.cb_security)
            form.addRow("Password:", self.ed_password)
            ed_plugin = QLineEdit(str(self.profile.extra.get("plugin", "")))
            form.addRow("Plugin (optional):", ed_plugin)
            self.extra_widgets["plugin"] = ed_plugin
        elif proto == ProtocolType.SOCKS:
            form.addRow("Username:", self.ed_username)
            form.addRow("Password:", self.ed_password)
        elif proto == ProtocolType.WIREGUARD:
            form.addRow("Private Key:", self.ed_user_id)
            self.ed_wg_pub = QLineEdit(self.profile.public_key)
            self.ed_wg_psk = QLineEdit(self.profile.preshared_key)
            self.ed_wg_addr = QLineEdit(self.profile.local_address or "172.16.0.2/32")
            self.ed_wg_res = QLineEdit(self.profile.reserved or "0,0,0")
            self.sp_wg_mtu = QSpinBox()
            self.sp_wg_mtu.setRange(576, 9000)
            self.sp_wg_mtu.setValue(int(self.profile.mtu or 1280))
            self.sp_wg_ka = QSpinBox()
            self.sp_wg_ka.setRange(0, 600)
            self.sp_wg_ka.setValue(int(self.profile.keepalive or 0))
            self.ed_wnoise = QLineEdit(self.profile.wnoise)
            self.ed_wnoisecount = QLineEdit(self.profile.wnoisecount)
            self.ed_wnoisedelay = QLineEdit(self.profile.wnoisedelay)
            self.ed_wpayloadsize = QLineEdit(self.profile.wpayloadsize)
            form.addRow("Peer Public Key:", self.ed_wg_pub)
            form.addRow("Preshared Key:", self.ed_wg_psk)
            form.addRow("Local Address:", self.ed_wg_addr)
            form.addRow("Reserved (b0,b1,b2):", self.ed_wg_res)
            form.addRow("MTU:", self.sp_wg_mtu)
            form.addRow("KeepAlive (s):", self.sp_wg_ka)
            form.addRow("wnoise (e.g. quic):", self.ed_wnoise)
            form.addRow("wnoisecount (e.g. 15):", self.ed_wnoisecount)
            form.addRow("wnoisedelay (e.g. 1-2):", self.ed_wnoisedelay)
            form.addRow("wpayloadsize (e.g. 5-10):", self.ed_wpayloadsize)
        elif proto == ProtocolType.HYSTERIA2:
            form.addRow("Auth Password:", self.ed_password)
            for key, label in (
                ("obfs", "Obfs Type (e.g. salamander):"),
                ("obfs_password", "Obfs Password:"),
                ("mport", "Port Hopping (mport):"),
                ("up_mbps", "Upload Mbps:"),
                ("down_mbps", "Download Mbps:"),
                ("pin_sha256", "Cert Pin SHA256:"),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, "")))
                form.addRow(label, w)
                self.extra_widgets[key] = w
        elif proto == ProtocolType.MASQUE:
            self.ed_wnoise = QLineEdit(self.profile.wnoise)
            self.ed_wnoisecount = QLineEdit(self.profile.wnoisecount)
            self.ed_wpayloadsize = QLineEdit(self.profile.wpayloadsize)
            for key, label, default in (
                ("transport", "Transport (http3/h2):", "http3"),
                ("dns", "MASQUE DNS:", "1.1.1.1"),
                ("pin_sha256", "Pin SHA256:", ""),
                ("ech_doh", "echConfigList / DoH:", ""),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w
            form.addRow("wnoise:", self.ed_wnoise)
            form.addRow("wnoisecount:", self.ed_wnoisecount)
            form.addRow("wpayloadsize:", self.ed_wpayloadsize)
        elif proto == ProtocolType.PSIPHON:
            cb_country = QComboBox()
            for code, name, flag in PSIPHON_COUNTRIES:
                cb_country.addItem(f"{flag} {code} — {name}", code)
            cur_c = str(self.profile.extra.get("country", "Auto"))
            idx = cb_country.findData(cur_c)
            if idx >= 0:
                cb_country.setCurrentIndex(idx)
            cb_proto = QComboBox()
            cb_proto.addItems(PSIPHON_PROTOCOLS)
            cb_proto.setCurrentText(str(self.profile.extra.get("psiphon_protocol", "auto")))
            ed_cdn_ips = QLineEdit(str(self.profile.extra.get("cdn_ips", "")))
            ed_cdn_sni = QLineEdit(str(self.profile.extra.get("cdn_sni", "")))
            form.addRow("Country:", cb_country)
            form.addRow("Protocol:", cb_proto)
            form.addRow("CDN IPs:", ed_cdn_ips)
            form.addRow("CDN SNI:", ed_cdn_sni)
            self.extra_widgets["country"] = cb_country
            self.extra_widgets["psiphon_protocol"] = cb_proto
            self.extra_widgets["cdn_ips"] = ed_cdn_ips
            self.extra_widgets["cdn_sni"] = ed_cdn_sni
        elif proto == ProtocolType.DNSTT:
            for key, label, default in (
                ("dns_ip", "DNS Resolver IP / DoH URL:", "8.8.8.8"),
                ("dns_port", "DNS Port:", "53"),
                ("dns_domain", "Tunnel Domain:", ""),
                ("dns_pubkey", "DNSTT Public Key:", self.profile.public_key),
                ("dns_protocol", "Protocol (udp/doh/dot):", "udp"),
                ("socks_user", "SOCKS User (optional):", ""),
                ("socks_pass", "SOCKS Pass (optional):", ""),
                ("vless_uuid", "VLESS UUID (optional):", ""),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w
        elif proto == ProtocolType.MASTERDNS:
            for key, label, default in (
                ("domains", "Domains:", ""),
                ("resolvers", "Resolvers:", "8.8.8.8"),
                ("encryption_key", "Encryption Key:", ""),
                ("encryption_method", "Encryption Method:", "chacha20"),
                ("min_upload_mtu", "Min Upload MTU:", "38"),
                ("max_upload_mtu", "Max Upload MTU:", "150"),
                ("min_download_mtu", "Min Download MTU:", "500"),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w
        elif proto == ProtocolType.FLOWDRIVER:
            for key, label, default in (
                ("target_ip", "Target IP:Port:", "216.239.38.120:443"),
                ("sni", "SNI:", "google.com"),
                ("host_header", "Host Header:", ""),
                ("refresh_rate_ms", "Refresh Rate (ms):", "200"),
                ("flush_rate_ms", "Flush Rate (ms):", "30"),
                ("credentials_json", "credentials.json / token:", ""),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w
        elif proto == ProtocolType.GOOSERELAY:
            for key, label, default in (
                ("sni_list", "SNI (comma separated):", "www.google.com"),
                ("script_key", "Script Key:", ""),
                ("permit", "Permit:", "default"),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w
        elif proto == ProtocolType.SKIRK:
            for key, label, default in (
                ("client_name", "Client Name:", "my-desktop"),
                ("permit", "Permit:", "default"),
            ):
                w = QLineEdit(str(self.profile.extra.get(key, default)))
                form.addRow(label, w)
                self.extra_widgets[key] = w

        # ---- Tab 2: Transport & TLS (for Xray/TLS protocols) ----
        if proto in (
            ProtocolType.VMESS,
            ProtocolType.VLESS,
            ProtocolType.MVLESS,
            ProtocolType.TROJAN,
            ProtocolType.SHADOWSOCKS,
            ProtocolType.HYSTERIA2,
            ProtocolType.MASQUE,
        ):
            tr_w = QWidget()
            tr_form = QFormLayout(tr_w)
            tabs.addTab(tr_w, "Transport & TLS")

            self.cb_network = QComboBox()
            self.cb_network.addItems(NETWORKS)
            self.cb_network.setCurrentText(self.profile.network or "tcp")
            self.cb_header_type = QComboBox()
            self.cb_header_type.setEditable(True)
            self.cb_header_type.addItems(HEADER_TYPES_TCP + HEADER_TYPES_KCP_QUIC[1:])
            self.cb_header_type.setCurrentText(self.profile.header_type or "none")
            self.ed_host = QLineEdit(self.profile.host)
            self.ed_path = QLineEdit(self.profile.path)
            self.ed_grpc_service = QLineEdit(self.profile.grpc_service_name)
            self.cb_grpc_mode = QComboBox()
            self.cb_grpc_mode.addItems(GRPC_MODES)
            self.cb_grpc_mode.setCurrentText(self.profile.grpc_mode or "gun")
            self.cb_xhttp_mode = QComboBox()
            self.cb_xhttp_mode.addItems(XHTTP_MODES)
            self.cb_xhttp_mode.setCurrentText(self.profile.xhttp_mode or "auto")

            self.cb_tls = QComboBox()
            self.cb_tls.addItems(STREAM_SECURITIES)
            self.cb_tls.setCurrentText(self.profile.tls or "")
            self.ed_sni = QLineEdit(self.profile.sni)
            self.cb_fp = QComboBox()
            self.cb_fp.setEditable(True)
            self.cb_fp.addItems(UTLS_FINGERPRINTS)
            self.cb_fp.setCurrentText(self.profile.fingerprint)
            self.cb_alpn = QComboBox()
            self.cb_alpn.setEditable(True)
            self.cb_alpn.addItems(ALPN_PRESETS)
            self.cb_alpn.setCurrentText(self.profile.alpn)
            self.chk_insecure = QCheckBox("Allow Insecure (Skip TLS Cert Verify)")
            self.chk_insecure.setChecked(bool(self.profile.allow_insecure))
            self.ed_pbk = QLineEdit(self.profile.public_key)
            self.ed_sid = QLineEdit(self.profile.short_id)
            self.ed_spx = QLineEdit(self.profile.spider_x)

            tr_form.addRow("Network:", self.cb_network)
            tr_form.addRow("Header Type:", self.cb_header_type)
            tr_form.addRow("Host:", self.ed_host)
            tr_form.addRow("Path:", self.ed_path)
            tr_form.addRow("gRPC Service Name:", self.ed_grpc_service)
            tr_form.addRow("gRPC Mode:", self.cb_grpc_mode)
            tr_form.addRow("XHTTP Mode:", self.cb_xhttp_mode)
            tr_form.addRow("Stream Security:", self.cb_tls)
            tr_form.addRow("SNI:", self.ed_sni)
            tr_form.addRow("uTLS Fingerprint:", self.cb_fp)
            tr_form.addRow("ALPN:", self.cb_alpn)
            tr_form.addRow("", self.chk_insecure)
            tr_form.addRow("REALITY Public Key (pbk):", self.ed_pbk)
            tr_form.addRow("REALITY Short ID (sid):", self.ed_sid)
            tr_form.addRow("REALITY SpiderX (spx):", self.ed_spx)

    def _on_save(self) -> None:
        proto = self.profile.protocol_enum
        self.profile.remarks = self.ed_remarks.text().strip() or proto.label

        if proto == ProtocolType.CUSTOM:
            raw = self.ed_json.toPlainText().strip()
            try:
                json.loads(raw)
            except json.JSONDecodeError as exc:
                QMessageBox.warning(self, "Invalid JSON", f"JSON syntax error: {exc}")
                return
            self.profile.raw_json = raw
            self.accept()
            return

        if proto == ProtocolType.CHAIN:
            ids: list[str] = []
            for i in range(self.chain_list.count()):
                it = self.chain_list.item(i)
                if it.checkState() == Qt.CheckState.Checked:
                    ids.append(str(it.data(256)))
            if len(ids) < 2:
                QMessageBox.warning(self, "Chain Config", "Select at least 2 hop servers.")
                return
            self.profile.chain_ids = ids
            self.accept()
            return

        self.profile.address = self.ed_address.text().strip()
        self.profile.port = self.sp_port.value()
        self.profile.user_id = self.ed_user_id.text().strip()
        self.profile.password = self.ed_password.text().strip()
        self.profile.username = self.ed_username.text().strip()
        self.profile.alter_id = self.sp_alter_id.value()
        if self.cb_security.currentText():
            self.profile.security = self.cb_security.currentText().strip()
        self.profile.encryption = self.ed_encryption.text().strip() or "none"
        self.profile.flow = self.cb_flow.currentText().strip()

        if proto == ProtocolType.WIREGUARD:
            self.profile.public_key = self.ed_wg_pub.text().strip()
            self.profile.preshared_key = self.ed_wg_psk.text().strip()
            self.profile.local_address = self.ed_wg_addr.text().strip() or "172.16.0.2/32"
            self.profile.reserved = self.ed_wg_res.text().strip()
            self.profile.mtu = self.sp_wg_mtu.value()
            self.profile.keepalive = self.sp_wg_ka.value()
            self.profile.wnoise = self.ed_wnoise.text().strip()
            self.profile.wnoisecount = self.ed_wnoisecount.text().strip()
            self.profile.wnoisedelay = self.ed_wnoisedelay.text().strip()
            self.profile.wpayloadsize = self.ed_wpayloadsize.text().strip()
        elif proto == ProtocolType.MASQUE:
            self.profile.wnoise = self.ed_wnoise.text().strip()
            self.profile.wnoisecount = self.ed_wnoisecount.text().strip()
            self.profile.wpayloadsize = self.ed_wpayloadsize.text().strip()

        for key, w in self.extra_widgets.items():
            if isinstance(w, QLineEdit):
                self.profile.extra[key] = w.text().strip()
            elif isinstance(w, QComboBox):
                self.profile.extra[key] = w.currentData() if w.currentData() is not None else w.currentText()

        if hasattr(self, "cb_network"):
            self.profile.network = self.cb_network.currentText().strip()
            self.profile.header_type = self.cb_header_type.currentText().strip()
            self.profile.host = self.ed_host.text().strip()
            self.profile.path = self.ed_path.text().strip()
            self.profile.grpc_service_name = self.ed_grpc_service.text().strip()
            self.profile.grpc_mode = self.cb_grpc_mode.currentText().strip()
            self.profile.xhttp_mode = self.cb_xhttp_mode.currentText().strip()
            self.profile.tls = self.cb_tls.currentText().strip()
            self.profile.sni = self.ed_sni.text().strip()
            self.profile.fingerprint = self.cb_fp.currentText().strip()
            self.profile.alpn = self.cb_alpn.currentText().strip()
            self.profile.allow_insecure = self.chk_insecure.isChecked()
            if proto != ProtocolType.WIREGUARD:
                self.profile.public_key = self.ed_pbk.text().strip()
            self.profile.short_id = self.ed_sid.text().strip()
            self.profile.spider_x = self.ed_spx.text().strip()

        self.accept()
