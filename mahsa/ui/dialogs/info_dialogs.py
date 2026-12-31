"""Logcat Viewer, Update GFW Params & Mahsa Xray-core Downloader, Announcements & About Dialogs."""

from __future__ import annotations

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
from mahsa.constants import ISP_PRESETS
from mahsa.core.assets_manager import AssetsManager
from mahsa.core.xray_manager import CoreManager
from mahsa.storage import StorageManager
from mahsa.ui.workers import FunctionWorker


class LogcatDialog(QDialog):
    def __init__(self, core: CoreManager, parent=None) -> None:
        super().__init__(parent)
        self.core = core
        self.setWindowTitle("Core Logs (Logcat)")
        self.resize(700, 480)

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Filter logs...")
        self.ed_search.textChanged.connect(self._reload)
        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self._reload)
        btn_copy = QPushButton("Copy All")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.text.toPlainText()))
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(lambda: (self.core.clear_logs(), self._reload()))
        top.addWidget(self.ed_search, 1)
        top.addWidget(btn_refresh)
        top.addWidget(btn_copy)
        top.addWidget(btn_clear)
        root.addLayout(top)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        root.addWidget(self.text, 1)

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)
        self._reload()

    def _reload(self) -> None:
        q = self.ed_search.text().strip().lower()
        lines = self.core.get_logs()
        if q:
            lines = [ln for ln in lines if q in ln.lower()]
        self.text.setPlainText("\n".join(lines))
        self.text.verticalScrollBar().setValue(self.text.verticalScrollBar().maximum())


class UpdateCoreAndGfwDialog(QDialog):
    def __init__(self, storage: StorageManager, core: CoreManager, assets: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.core = core
        self.assets = assets
        self._worker: FunctionWorker | None = None
        self.setWindowTitle("Update GFW Parameters & Mahsa Xray-core")
        self.resize(540, 400)

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.lbl_app = QLabel(f"v{__version__} ({__repo__})")
        self.lbl_xray = QLabel(core.get_xray_version())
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

        self.progress = QProgressBar()
        self.lbl_status = QLabel("Ready.")
        root.addWidget(self.progress)
        root.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        self.btn_check = QPushButton("Check Updates")
        self.btn_check.clicked.connect(self._check_updates)
        self.btn_dl_xray = QPushButton("Download / Update Mahsa Xray-core")
        self.btn_dl_xray.setObjectName("primaryBtn")
        self.btn_dl_xray.clicked.connect(self._download_xray)
        btn_apply_isp = QPushButton("Apply ISP GFW Params")
        btn_apply_isp.clicked.connect(self._apply_isp)
        btns.addWidget(self.btn_check)
        btns.addWidget(self.btn_dl_xray)
        btns.addWidget(btn_apply_isp)
        root.addLayout(btns)

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _check_updates(self) -> None:
        self.btn_check.setEnabled(False)
        self.lbl_status.setText("Checking GitHub releases...")
        self._worker = FunctionWorker(self.assets.check_updates)
        self._worker.finished_result.connect(self._on_checked)
        self._worker.failed.connect(lambda e: (self.btn_check.setEnabled(True), self.lbl_status.setText(f"Error: {e}")))
        self._worker.start()

    def _on_checked(self, info: dict[str, str]) -> None:
        self.btn_check.setEnabled(True)
        self.lbl_latest.setText(f"App: {info['app_latest']} | Mahsa Xray-core: {info['xray_latest']}")
        self.lbl_status.setText("Update check complete.")

    def _download_xray(self) -> None:
        self.btn_dl_xray.setEnabled(False)
        self.progress.setValue(10)
        self.lbl_status.setText("Downloading Mahsa Xray-core from GFW-knocker/Xray-core...")
        self._worker = FunctionWorker(self.core.download_mahsa_xray)
        self._worker.finished_result.connect(self._on_dl_done)
        self._worker.failed.connect(lambda e: (self.btn_dl_xray.setEnabled(True), QMessageBox.warning(self, "Download Failed", e)))
        self._worker.start()

    def _on_dl_done(self, path) -> None:
        self.btn_dl_xray.setEnabled(True)
        self.progress.setValue(100)
        self.lbl_xray.setText(self.core.get_xray_version())
        self.lbl_status.setText(f"Installed successfully: {path}")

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


class AboutAndHelpDialog(QDialog):
    def __init__(self, assets: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.assets = assets
        self._worker: FunctionWorker | None = None
        self.setWindowTitle(f"About & Help — {__app_name__}")
        self.resize(560, 440)

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # About
        w_about = QTextBrowser()
        w_about.setOpenExternalLinks(True)
        w_about.setHtml(
            f"<h2>{__app_name__} v{__version__}</h2>"
            "<p>Complete cross-platform Windows & Linux desktop rewrite of "
            "<a href='https://github.com/GFW-knocker/MahsaNG'>GFW-knocker/MahsaNG</a>.</p>"
            f"<p><b>Repository:</b> <a href='https://github.com/{__repo__}'>https://github.com/{__repo__}</a><br>"
            "<b>Maintainer:</b> Badgertronics<br>"
            "<b>Core Engine:</b> <a href='https://github.com/GFW-knocker/Xray-core'>Mahsa Xray-core</a><br>"
            "<b>License:</b> GNU GPL v3.0</p>"
            "<p>Includes TLS/HTTPS Fragment, DoH over Fragment, Fake Host, WireGuard/WARP Noise & Chaining, "
            "MASQUE, YouTube ServerLess Direct, Rotating Configs, CDN IP & DNS Scanners, Telegram Proxy Finder, "
            "Ads/Malicious Blocker, Encrypted Backup, and System Proxy / TUN VPN modes.</p>"
        )
        tabs.addTab(w_about, "About")

        # Announcements / Help
        w_ann = QWidget()
        al = QVBoxLayout(w_ann)
        self.ann_browser = QTextBrowser()
        self.ann_browser.setHtml("<p>Click 'Load Announcements' to fetch latest MahsaNG announcements.</p>")
        btn_load = QPushButton("Load Remote Announcements")
        btn_load.clicked.connect(self._load_ann)
        al.addWidget(self.ann_browser, 1)
        al.addWidget(btn_load)
        tabs.addTab(w_ann, "Announcements & Help")

        # Privacy & Terms
        w_priv = QTextBrowser()
        w_priv.setPlainText(
            "Privacy Policy & Terms of Service:\n\n"
            "1. MahsaNG Desktop runs locally on your Windows or Linux computer.\n"
            "2. All server configs, subscriptions, routing rules, and WARP keys are stored locally in your user config directory.\n"
            "3. No telemetry, ads, or analytics are collected by MahsaNG Desktop.\n"
            "4. System proxy settings are automatically restored when disconnecting or exiting.\n"
            "5. Use responsibly in accordance with applicable laws."
        )
        tabs.addTab(w_priv, "Privacy & Terms")

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _load_ann(self) -> None:
        self.ann_browser.setHtml("<p>Fetching announcements...</p>")
        self._worker = FunctionWorker(self.assets.fetch_announcements)
        self._worker.finished_result.connect(lambda res: self.ann_browser.setHtml(f"<p><b>{res[0]}</b></p><hr>{res[1]}"))
        self._worker.failed.connect(lambda e: self.ann_browser.setPlainText(f"Failed to load: {e}"))
        self._worker.start()
