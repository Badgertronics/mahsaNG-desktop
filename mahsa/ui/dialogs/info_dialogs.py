"""Logcat + Crash Logs Viewer, Live-Progress Mahsa Xray-core Downloader, Announcements & About Dialogs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from mahsa import __app_name__, __repo__, __version__
from mahsa.constants import ISP_PRESETS, get_bundled_assets_dir
from mahsa.core.assets_manager import AssetsManager
from mahsa.core.xray_manager import CoreManager
from mahsa.crash_logger import clear_crash_log, get_crash_log_path, read_crash_log
from mahsa.i18n import tr_help
from mahsa.storage import StorageManager
from mahsa.ui.icons import get_icon
from mahsa.ui.widgets.modern_controls import HelpBadge
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class LogcatDialog(QDialog):
    def __init__(self, core: CoreManager, parent=None) -> None:
        super().__init__(parent)
        self.core = core
        self.setWindowTitle("Logs (Logcat & Crash Logs)")
        self.resize(740, 500)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("logcat", core.storage.settings.language), self))
        root.addLayout(hdr)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- Tab 1: Core Logcat ----
        w_core = QWidget()
        cl = QVBoxLayout(w_core)
        top = QHBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Filter core logs...")
        self.ed_search.textChanged.connect(self._reload)
        btn_refresh = QPushButton(get_icon("refresh", "#34d399"), " Refresh")
        btn_refresh.clicked.connect(self._reload)
        btn_copy = QPushButton(get_icon("copy", "#34d399"), " Copy")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.text.toPlainText()))
        btn_clear = QPushButton(get_icon("trash", "#f87171"), " Clear")
        btn_clear.clicked.connect(lambda: (self.core.clear_logs(), self._reload()))
        top.addWidget(self.ed_search, 1)
        top.addWidget(btn_refresh)
        top.addWidget(btn_copy)
        top.addWidget(btn_clear)
        cl.addLayout(top)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        cl.addWidget(self.text, 1)
        tabs.addTab(w_core, get_icon("log", "#34d399"), "Core Logcat")

        # ---- Tab 2: Crash Logs ----
        w_crash = QWidget()
        crl = QVBoxLayout(w_crash)
        cr_top = QHBoxLayout()
        crash_path = get_crash_log_path(self.core.storage.data_dir)
        lbl_path = QLabel(f"Crash Log: {crash_path}")
        btn_cr_ref = QPushButton(get_icon("refresh", "#34d399"), " Refresh")
        btn_cr_ref.clicked.connect(self._reload_crash)
        btn_cr_copy = QPushButton(get_icon("copy", "#34d399"), " Copy")
        btn_cr_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.crash_text.toPlainText()))
        btn_cr_open = QPushButton("Open Folder")
        btn_cr_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(crash_path.parent))))
        btn_cr_clr = QPushButton(get_icon("trash", "#f87171"), " Clear")
        btn_cr_clr.clicked.connect(lambda: (clear_crash_log(self.core.storage.data_dir), self._reload_crash()))
        cr_top.addWidget(lbl_path, 1)
        cr_top.addWidget(btn_cr_ref)
        cr_top.addWidget(btn_cr_copy)
        cr_top.addWidget(btn_cr_open)
        cr_top.addWidget(btn_cr_clr)
        crl.addLayout(cr_top)

        self.crash_text = QPlainTextEdit()
        self.crash_text.setReadOnly(True)
        crl.addWidget(self.crash_text, 1)
        tabs.addTab(w_crash, get_icon("shield_alert", "#f87171"), "Crash Logs")

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)
        self._reload()
        self._reload_crash()

    def _reload(self) -> None:
        q = self.ed_search.text().strip().lower()
        lines = self.core.get_logs()
        if q:
            lines = [ln for ln in lines if q in ln.lower()]
        self.text.setPlainText("\n".join(lines))
        self.text.verticalScrollBar().setValue(self.text.verticalScrollBar().maximum())

    def _reload_crash(self) -> None:
        txt = read_crash_log(self.core.storage.data_dir)
        self.crash_text.setPlainText(txt or "No crashes recorded.")
        self.crash_text.verticalScrollBar().setValue(self.crash_text.verticalScrollBar().maximum())


class UpdateCoreAndGfwDialog(QDialog, WorkerMixin):
    def __init__(self, storage: StorageManager, core: CoreManager, assets: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.core = core
        self.assets = assets
        self.setWindowTitle("Update GFW Parameters & Mahsa Xray-core")
        self.resize(560, 400)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("update_core", storage.settings.language), self))
        root.addLayout(hdr)
        form = QFormLayout()
        self.lbl_app = QLabel(f"v{__version__} ({__repo__})")
        self.lbl_xray = QLabel("Checking installed core...")
        self.lbl_latest = QLabel("Click 'Check Updates' to query GitHub releases.")

        self.cb_isp = QComboBox()
        for code, data in ISP_PRESETS.items():
            self.cb_isp.addItem(str(data["name"]), code)
        idx = self.cb_isp.findData(storage.settings.isp)
        if idx >= 0:
            self.cb_isp.setCurrentIndex(idx)

        form.addRow("App Version:", self.lbl_app)
        form.addRow("Installed Xray-core:", self.lbl_xray)
        form.addRow("Latest Releases:", self.lbl_latest)
        form.addRow("ISP Fragment Preset:", self.cb_isp)
        root.addLayout(form)

        prog_row = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        prog_row.addWidget(self.spinner)
        prog_row.addWidget(self.progress, 1)
        root.addLayout(prog_row)

        self.lbl_status = QLabel("Ready.")
        root.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        self.btn_check = QPushButton(get_icon("refresh", "#34d399"), " Check Updates")
        self.btn_check.clicked.connect(self._check_updates)
        self.btn_dl_xray = QPushButton(get_icon("update", "#ffffff"), " Download / Update Xray-core")
        self.btn_dl_xray.setObjectName("primaryBtn")
        self.btn_dl_xray.clicked.connect(self._download_xray)
        btn_apply_isp = QPushButton(get_icon("fragment", "#fbbf24"), " Apply ISP Params")
        btn_apply_isp.clicked.connect(self._apply_isp)
        btns.addWidget(self.btn_check)
        btns.addWidget(self.btn_dl_xray)
        btns.addWidget(btn_apply_isp)
        root.addLayout(btns)

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

        # Load installed Xray version asynchronously so opening dialog never blocks UI
        self.run_bg(self.core.get_xray_version, on_ok=lambda v: self.lbl_xray.setText(str(v)))

    def _check_updates(self) -> None:
        self.btn_check.setEnabled(False)
        self.spinner.start()
        self.lbl_status.setText("Checking GitHub releases...")
        self.run_bg(
            self.assets.check_updates,
            on_ok=self._on_checked,
            on_err=lambda e: (self.btn_check.setEnabled(True), self.spinner.stop(), self.lbl_status.setText(f"Error: {e}")),
        )

    def _on_checked(self, info: dict[str, str]) -> None:
        self.btn_check.setEnabled(True)
        self.spinner.stop()
        self.lbl_latest.setText(f"App: {info['app_latest']} | Mahsa Xray-core: {info['xray_latest']}")
        self.lbl_status.setText("Update check complete.")

    def _download_xray(self) -> None:
        self.btn_dl_xray.setEnabled(False)
        self.spinner.start()
        self.progress.setValue(2)
        self.lbl_status.setText("Starting download from GFW-knocker/Xray-core...")
        proxy_p = self.core.active_http_port if self.core.is_running else None
        self.run_bg(
            self.core.download_mahsa_xray,
            http_proxy_port=proxy_p,
            pass_progress=True,
            on_progress=self._on_dl_progress,
            on_ok=self._on_dl_done,
            on_err=self._on_dl_err,
        )

    def _on_dl_progress(self, pct: int, msg: str) -> None:
        self.progress.setValue(pct)
        self.lbl_status.setText(msg)

    def _on_dl_done(self, path) -> None:
        self.btn_dl_xray.setEnabled(True)
        self.spinner.stop()
        self.progress.setValue(100)
        self.lbl_status.setText(f"Installed successfully: {path}")
        self.run_bg(self.core.get_xray_version, on_ok=lambda v: self.lbl_xray.setText(str(v)))

    def _on_dl_err(self, err: str) -> None:
        self.btn_dl_xray.setEnabled(True)
        self.spinner.stop()
        self.lbl_status.setText(f"Download failed: {err}")
        QMessageBox.warning(self, "Download Failed", err)

    def _apply_isp(self) -> None:
        code = str(self.cb_isp.currentData() or "mci")
        preset = ISP_PRESETS.get(code, ISP_PRESETS["other"])
        self.storage.settings.isp = code
        self.storage.settings.fragment.mode = "tls"
        self.storage.settings.fragment.packets = str(preset["packets"])
        self.storage.settings.fragment.length = str(preset["length"])
        self.storage.settings.fragment.interval = str(preset["interval"])
        self.storage.settings.remote_dns = str(preset["doh"])
        self.storage.save_settings()
        QMessageBox.information(self, "Applied", f"Applied optimized GFW Fragment & DoH parameters for {preset['name']}.")

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)


class AboutAndHelpDialog(QDialog, WorkerMixin):
    def __init__(self, assets: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.assets = assets
        self.setWindowTitle(f"About & Help — {__app_name__}")
        self.resize(580, 480)

        root = QVBoxLayout(self)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("about", lang), self))
        root.addLayout(hdr)
        logo_path = get_bundled_assets_dir() / "mahsa_logo.jpg"
        if logo_path.exists():
            lbl_logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
            pix = QPixmap(str(logo_path))
            lbl_logo.setPixmap(pix.scaledToHeight(96, Qt.TransformationMode.SmoothTransformation))
            root.addWidget(lbl_logo)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        w_about = QTextBrowser()
        w_about.setOpenExternalLinks(True)
        w_about.setHtml(
            f"<h2>{__app_name__} v{__version__}</h2>"
            "<p>Cross-platform Windows & Linux desktop rewrite of "
            "<a href='https://github.com/GFW-knocker/MahsaNG'>GFW-knocker/MahsaNG</a>.</p>"
            f"<p><b>Repository:</b> <a href='https://github.com/{__repo__}'>https://github.com/{__repo__}</a><br>"
            "<b>Maintainer:</b> Badgertronics<br>"
            "<b>Core Engine:</b> <a href='https://github.com/GFW-knocker/Xray-core'>Mahsa Xray-core</a><br>"
            "<b>License:</b> GNU GPL v3.0</p>"
            "<p>Includes native Mahsa Xray-core support for VMess, VLESS, MVLESS, Trojan, Shadowsocks, WireGuard Noise, "
            "MASQUE, Hysteria2, DNSTT, TLS/HTTPS Fragment, DoH over Fragment, Fake Host, WARP Chaining, "
            "YouTube ServerLess Direct, Rotating Configs, CDN/DNS Scanners, Ads/Malicious Blocker, and Encrypted Backup.</p>"
        )
        tabs.addTab(w_about, "About")

        w_ann = QWidget()
        al = QVBoxLayout(w_ann)
        self.ann_browser = QTextBrowser()
        self.ann_browser.setHtml("<p>Click 'Load Announcements' to fetch latest MahsaNG announcements.</p>")
        btn_load = QPushButton(get_icon("refresh", "#34d399"), " Load Remote Announcements")
        btn_load.clicked.connect(self._load_ann)
        al.addWidget(self.ann_browser, 1)
        al.addWidget(btn_load)
        tabs.addTab(w_ann, "Announcements & Help")

        w_priv = QTextBrowser()
        w_priv.setPlainText(
            "Privacy Policy & Terms of Service:\n\n"
            "1. MahsaNG Desktop runs locally on your Windows or Linux computer.\n"
            "2. All server configs, subscriptions, routing rules, and WARP keys are stored locally.\n"
            "3. No telemetry, ads, or analytics are collected.\n"
            "4. System proxy settings are automatically restored when disconnecting or exiting."
        )
        tabs.addTab(w_priv, "Privacy & Terms")

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _load_ann(self) -> None:
        self.ann_browser.setHtml("<p>Fetching announcements...</p>")
        self.run_bg(
            self.assets.fetch_announcements,
            on_ok=lambda res: self.ann_browser.setHtml(f"<p><b>{res[0]}</b></p><hr>{res[1]}"),
            on_err=lambda e: self.ann_browser.setPlainText(f"Failed to load: {e}"),
        )

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)
