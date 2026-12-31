"""CDN Clean IP Scanner, DNS Scanner, Telegram Proxy Finder, Network Tools & Speed Test Dialogs."""

from __future__ import annotations

import json
import threading

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from mahsa.constants import CLOUDFLARE_CIDRS
from mahsa.core.system_net import (
    check_http_url,
    check_tcp_port,
    fetch_ip_info,
    get_lan_ips,
    icmp_ping,
    resolve_dns_direct,
)
from mahsa.services.scanners import DnsScanResult, IpScanResult, scan_cdn_ips, scan_dns_servers
from mahsa.services.speedtest import SpeedTestResult, run_updl_speedtest
from mahsa.services.telegram_proxy import (
    TelegramProxy,
    fetch_telegram_proxies,
    local_socks_tg_link,
    ping_telegram_proxies,
)
from mahsa.ui.widgets.qr_dialog import QRShareDialog
from mahsa.ui.workers import FunctionWorker


class CdnIpScannerDialog(QDialog):
    def __init__(self, *, apply_ip_cb=None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CDN Clean IP Scanner (Cloudflare / Custom CIDR)")
        self.resize(680, 560)
        self.apply_ip_cb = apply_ip_cb
        self._cancel = threading.Event()
        self._worker: FunctionWorker | None = None
        self.results: list[IpScanResult] = []

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_cidrs = QLineEdit(", ".join(CLOUDFLARE_CIDRS[:4]))
        self.sp_port = QSpinBox()
        self.sp_port.setRange(1, 65535)
        self.sp_port.setValue(443)
        self.ed_sni = QLineEdit("speed.cloudflare.com")
        self.sp_sample = QSpinBox()
        self.sp_sample.setRange(5, 500)
        self.sp_sample.setValue(40)
        self.sp_max_ms = QSpinBox()
        self.sp_max_ms.setRange(100, 10000)
        self.sp_max_ms.setValue(1500)
        self.chk_tls = QCheckBox("Verify TLS/SNI Handshake")
        self.chk_tls.setChecked(True)

        form.addRow("CIDR / IP List:", self.ed_cidrs)
        form.addRow("Port:", self.sp_port)
        form.addRow("SNI Host:", self.ed_sni)
        form.addRow("Sample Count:", self.sp_sample)
        form.addRow("Max Latency (ms):", self.sp_max_ms)
        form.addRow("", self.chk_tls)
        root.addLayout(form)

        ctrl = QHBoxLayout()
        self.btn_start = QPushButton("Start Scan")
        self.btn_start.setObjectName("primaryBtn")
        self.btn_start.clicked.connect(self._start_scan)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_scan)
        ctrl.addWidget(self.btn_start)
        ctrl.addWidget(self.btn_stop)
        root.addLayout(ctrl)

        self.progress = QProgressBar()
        root.addWidget(self.progress)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["IP Address", "Port", "Latency (ms)", "TLS"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        exp = QHBoxLayout()
        btn_copy_one = QPushButton("Copy Selected IP")
        btn_copy_one.clicked.connect(self._copy_selected)
        btn_copy_all = QPushButton("Copy All IPs")
        btn_copy_all.clicked.connect(self._copy_all)
        btn_copy_json = QPushButton("Copy JSON")
        btn_copy_json.clicked.connect(self._copy_json)
        btn_apply = QPushButton("Apply Selected to Server / WARP")
        btn_apply.setObjectName("primaryBtn")
        btn_apply.clicked.connect(self._apply_selected)
        exp.addWidget(btn_copy_one)
        exp.addWidget(btn_copy_all)
        exp.addWidget(btn_copy_json)
        exp.addWidget(btn_apply)
        root.addLayout(exp)

    def _start_scan(self) -> None:
        self._cancel.clear()
        self.results.clear()
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        cidrs = [c.strip() for c in self.ed_cidrs.text().split(",") if c.strip()]

        self._worker = FunctionWorker(
            scan_cdn_ips,
            cidrs,
            port=self.sp_port.value(),
            sni=self.ed_sni.text().strip(),
            sample_size=self.sp_sample.value(),
            max_latency_ms=self.sp_max_ms.value(),
            check_tls=self.chk_tls.isChecked(),
            cancel_event=self._cancel,
        )
        self._worker.finished_result.connect(self._on_done)
        self._worker.failed.connect(self._on_err)
        self._worker.start()

    def _stop_scan(self) -> None:
        self._cancel.set()

    def _on_done(self, items: list[IpScanResult]) -> None:
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.progress.setValue(100)
        self.results = items
        self.table.setRowCount(len(items))
        for r, item in enumerate(items):
            self.table.setItem(r, 0, QTableWidgetItem(item.ip))
            self.table.setItem(r, 1, QTableWidgetItem(str(item.port)))
            self.table.setItem(r, 2, QTableWidgetItem(f"{item.latency_ms} ms"))
            self.table.setItem(r, 3, QTableWidgetItem("OK" if item.tls_ok else "TCP"))

    def _on_err(self, err: str) -> None:
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        QMessageBox.warning(self, "Scan Error", err)

    def _selected_ip(self) -> str:
        row = self.table.currentRow()
        if 0 <= row < len(self.results):
            return self.results[row].ip
        return ""

    def _copy_selected(self) -> None:
        ip = self._selected_ip()
        if ip:
            QApplication.clipboard().setText(ip)

    def _copy_all(self) -> None:
        if self.results:
            QApplication.clipboard().setText("\n".join(r.ip for r in self.results))

    def _copy_json(self) -> None:
        if self.results:
            QApplication.clipboard().setText(
                json.dumps([{"ip": r.ip, "port": r.port, "latency_ms": r.latency_ms} for r in self.results], indent=2)
            )

    def _apply_selected(self) -> None:
        ip = self._selected_ip()
        if ip and self.apply_ip_cb:
            self.apply_ip_cb(ip)
            QMessageBox.information(self, "Applied", f"Applied clean IP {ip} to selected config / WARP.")


class DnsScannerDialog(QDialog):
    def __init__(self, *, apply_dns_cb=None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("DNS & DoH Scanner (with Poisoning Detection)")
        self.resize(680, 480)
        self.apply_dns_cb = apply_dns_cb
        self.results: list[DnsScanResult] = []
        self._worker: FunctionWorker | None = None

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ed_domain = QLineEdit("youtube.com")
        self.btn_scan = QPushButton("Scan DNS Servers")
        self.btn_scan.setObjectName("primaryBtn")
        self.btn_scan.clicked.connect(self._scan)
        top.addWidget(QLabel("Test Domain:"))
        top.addWidget(self.ed_domain, 1)
        top.addWidget(self.btn_scan)
        root.addLayout(top)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Name", "IP", "UDP Ping", "DoH Ping", "Resolved", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        btns = QHBoxLayout()
        btn_apply = QPushButton("Apply Selected DNS to Settings")
        btn_apply.setObjectName("primaryBtn")
        btn_apply.clicked.connect(self._apply)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_apply)
        btns.addStretch(1)
        btns.addWidget(btn_close)
        root.addLayout(btns)

    def _scan(self) -> None:
        self.btn_scan.setEnabled(False)
        self._worker = FunctionWorker(scan_dns_servers, test_domain=self.ed_domain.text().strip() or "youtube.com")
        self._worker.finished_result.connect(self._on_done)
        self._worker.failed.connect(lambda e: (self.btn_scan.setEnabled(True), QMessageBox.warning(self, "Error", e)))
        self._worker.start()

    def _on_done(self, items: list[DnsScanResult]) -> None:
        self.btn_scan.setEnabled(True)
        self.results = items
        self.table.setRowCount(len(items))
        for r, it in enumerate(items):
            self.table.setItem(r, 0, QTableWidgetItem(it.name))
            self.table.setItem(r, 1, QTableWidgetItem(it.ip))
            self.table.setItem(r, 2, QTableWidgetItem(f"{it.udp_ms} ms" if it.udp_ms > 0 else "Fail"))
            self.table.setItem(r, 3, QTableWidgetItem(f"{it.doh_ms} ms" if it.doh_ms > 0 else "—"))
            self.table.setItem(r, 4, QTableWidgetItem(it.resolved_ip or "—"))
            status = "POISONED!" if it.poisoned else ("Clean" if (it.udp_ms > 0 or it.doh_ms > 0) else "Unreachable")
            self.table.setItem(r, 5, QTableWidgetItem(status))

    def _apply(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.results) and self.apply_dns_cb:
            it = self.results[row]
            self.apply_dns_cb(it.doh_url or it.ip, it.ip)
            QMessageBox.information(self, "Applied", f"Remote DNS updated to {it.doh_url or it.ip}")


class TelegramProxyDialog(QDialog):
    def __init__(self, *, socks_port: int = 10808, http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Telegram Proxy Finder (MTProto & Local SOCKS5)")
        self.resize(650, 480)
        self.socks_port = socks_port
        self.http_proxy_port = http_proxy_port
        self.proxies: list[TelegramProxy] = []
        self._worker: FunctionWorker | None = None

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.btn_fetch = QPushButton("Fetch & Test MTProto Proxies")
        self.btn_fetch.setObjectName("primaryBtn")
        self.btn_fetch.clicked.connect(self._fetch)
        btn_local = QPushButton(f"Open Local SOCKS5 (127.0.0.1:{socks_port}) in Telegram")
        btn_local.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(local_socks_tg_link(self.socks_port))))
        top.addWidget(self.btn_fetch)
        top.addWidget(btn_local)
        root.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Server", "Port", "Country", "Ping"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        btns = QHBoxLayout()
        btn_copy = QPushButton("Copy tg:// Link")
        btn_copy.clicked.connect(self._copy)
        btn_open = QPushButton("Open in Telegram")
        btn_open.setObjectName("primaryBtn")
        btn_open.clicked.connect(self._open)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_copy)
        btns.addWidget(btn_open)
        btns.addStretch(1)
        btns.addWidget(btn_close)
        root.addLayout(btns)

    def _fetch(self) -> None:
        self.btn_fetch.setEnabled(False)

        def _work() -> list[TelegramProxy]:
            items = fetch_telegram_proxies(http_proxy_port=self.http_proxy_port)
            return ping_telegram_proxies(items)

        self._worker = FunctionWorker(_work)
        self._worker.finished_result.connect(self._on_done)
        self._worker.failed.connect(lambda e: (self.btn_fetch.setEnabled(True), QMessageBox.warning(self, "Error", e)))
        self._worker.start()

    def _on_done(self, items: list[TelegramProxy]) -> None:
        self.btn_fetch.setEnabled(True)
        self.proxies = items
        self.table.setRowCount(len(items))
        for r, p in enumerate(items):
            self.table.setItem(r, 0, QTableWidgetItem(p.host))
            self.table.setItem(r, 1, QTableWidgetItem(str(p.port)))
            self.table.setItem(r, 2, QTableWidgetItem(p.country or "—"))
            self.table.setItem(r, 3, QTableWidgetItem(f"{p.latency_ms} ms" if p.latency_ms > 0 else "Timeout"))

    def _copy(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.proxies):
            QApplication.clipboard().setText(self.proxies[row].https_link)

    def _open(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.proxies):
            QDesktopServices.openUrl(QUrl(self.proxies[row].tg_link))


class NetworkToolsDialog(QDialog):
    def __init__(self, *, socks_port: int = 10808, http_port: int = 10809, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Network Tools & LAN Info")
        self.resize(620, 520)
        self.socks_port = socks_port
        self.http_port = http_port
        self._worker: FunctionWorker | None = None

        root = QVBoxLayout(self)
        target_row = QHBoxLayout()
        self.ed_host = QLineEdit("google.com")
        self.sp_port = QSpinBox()
        self.sp_port.setRange(1, 65535)
        self.sp_port.setValue(443)
        target_row.addWidget(QLabel("Host/IP:"))
        target_row.addWidget(self.ed_host, 1)
        target_row.addWidget(QLabel("Port:"))
        target_row.addWidget(self.sp_port)
        root.addLayout(target_row)

        row1 = QHBoxLayout()
        for label, fn in (
            ("LAN Info", self._show_lan),
            ("LAN QR", self._show_lan_qr),
            ("Direct IP", lambda: self._run_bg(lambda: json.dumps(fetch_ip_info(None), indent=2))),
            ("VPN IP", lambda: self._run_bg(lambda: json.dumps(fetch_ip_info(self.http_port), indent=2))),
        ):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row1.addWidget(b)
        root.addLayout(row1)

        row2 = QHBoxLayout()
        for label, fn in (
            ("DNS Direct", lambda: self._run_bg(lambda: "\n".join(resolve_dns_direct(self.ed_host.text().strip())))),
            ("Ping", lambda: self._run_bg(lambda: icmp_ping(self.ed_host.text().strip()))),
            ("TCP Check", lambda: self._run_bg(lambda: check_tcp_port(self.ed_host.text().strip(), self.sp_port.value())[2])),
            ("HTTP Direct", lambda: self._run_bg(lambda: check_http_url(self.ed_host.text().strip(), None)[2])),
            ("HTTP via VPN", lambda: self._run_bg(lambda: check_http_url(self.ed_host.text().strip(), self.http_port)[2])),
        ):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row2.addWidget(b)
        root.addLayout(row2)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output, 1)

        btns = QHBoxLayout()
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.output.clear)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_clear)
        btns.addStretch(1)
        btns.addWidget(btn_close)
        root.addLayout(btns)
        self._show_lan()

    def _show_lan(self) -> None:
        ips = get_lan_ips()
        lines = [
            "=== Local LAN Proxy Info ===",
            f"LAN IPs: {', '.join(ips)}",
            f"HTTP Proxy:  http://{ips[0]}:{self.http_port}",
            f"SOCKS5 Proxy: socks5://{ips[0]}:{self.socks_port}",
            "(Enable 'Allow LAN / Proxy Sharing' in Settings to accept LAN devices.)",
        ]
        self.output.appendPlainText("\n".join(lines) + "\n")

    def _show_lan_qr(self) -> None:
        ip = get_lan_ips()[0]
        QRShareDialog("LAN SOCKS5 Proxy", f"socks://{ip}:{self.socks_port}#MahsaNG-LAN", self).exec()

    def _run_bg(self, fn) -> None:
        self.output.appendPlainText("Running...")
        self._worker = FunctionWorker(fn)
        self._worker.finished_result.connect(lambda res: self.output.appendPlainText(str(res) + "\n"))
        self._worker.failed.connect(lambda err: self.output.appendPlainText(f"Error: {err}\n"))
        self._worker.start()


class SpeedTestDialog(QDialog):
    def __init__(self, http_port: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Upload / Download Speed Test")
        self.resize(420, 260)
        self.http_port = http_port
        self._worker: FunctionWorker | None = None

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.sp_size = QSpinBox()
        self.sp_size.setRange(64, 51200)
        self.sp_size.setValue(1024)
        self.sp_size.setSuffix(" KB")
        self.chk_dl = QCheckBox("Test Download Speed")
        self.chk_dl.setChecked(True)
        self.chk_ul = QCheckBox("Test Upload Speed")
        self.chk_ul.setChecked(True)
        form.addRow("Payload Size:", self.sp_size)
        form.addRow("", self.chk_dl)
        form.addRow("", self.chk_ul)
        root.addLayout(form)

        self.lbl_res = QLabel("Ready. Connect to a server before running speed test.")
        self.lbl_res.setWordWrap(True)
        root.addWidget(self.lbl_res)

        btns = QHBoxLayout()
        self.btn_run = QPushButton("Start Speed Test")
        self.btn_run.setObjectName("primaryBtn")
        self.btn_run.clicked.connect(self._start)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(self.btn_run)
        btns.addWidget(btn_close)
        root.addLayout(btns)

    def _start(self) -> None:
        self.btn_run.setEnabled(False)
        self.lbl_res.setText("Testing speed through active proxy...")
        self._worker = FunctionWorker(
            run_updl_speedtest,
            self.http_port,
            self.sp_size.value(),
            test_download=self.chk_dl.isChecked(),
            test_upload=self.chk_ul.isChecked(),
        )
        self._worker.finished_result.connect(self._on_done)
        self._worker.failed.connect(lambda e: (self.btn_run.setEnabled(True), self.lbl_res.setText(f"Error: {e}")))
        self._worker.start()

    def _on_done(self, res: SpeedTestResult) -> None:
        self.btn_run.setEnabled(True)
        if res.error:
            self.lbl_res.setText(f"Speed test failed: {res.error}")
        else:
            self.lbl_res.setText(
                f"Download: {res.download_mbps:.2f} Mbps ({res.download_elapsed_s:.2f}s)\n"
                f"Upload:   {res.upload_mbps:.2f} Mbps ({res.upload_elapsed_s:.2f}s)"
            )
