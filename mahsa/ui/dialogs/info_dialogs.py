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
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.storage import StorageManager
from mahsa.ui.icons import get_icon
from mahsa.ui.widgets.modern_controls import HelpBadge
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class LogcatDialog(QDialog):
    def __init__(self, core: CoreManager, parent=None) -> None:
        super().__init__(parent)
        self.core = core
        lang = core.storage.settings.language
        self.setWindowTitle(tr("logcat_title", lang))
        self.resize(740, 500)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("logcat", lang), self))
        root.addLayout(hdr)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- Tab 1: Core Logcat ----
        w_core = QWidget()
        cl = QVBoxLayout(w_core)
        top = QHBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(tr("ph_filter_logs", lang))
        self.ed_search.textChanged.connect(self._reload)
        btn_refresh = QPushButton(get_icon("refresh", "#34d399"), f" {tr('btn_refresh', lang)}")
        btn_refresh.clicked.connect(self._reload)
        btn_copy = QPushButton(get_icon("copy", "#34d399"), f" {tr('btn_copy', lang)}")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.text.toPlainText()))
        btn_clear = QPushButton(get_icon("trash", "#f87171"), f" {tr('btn_clear', lang)}")
        btn_clear.clicked.connect(lambda: (self.core.clear_logs(), self._reload()))
        top.addWidget(self.ed_search, 1)
        top.addWidget(btn_refresh)
        top.addWidget(btn_copy)
        top.addWidget(btn_clear)
        cl.addLayout(top)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        cl.addWidget(self.text, 1)
        tabs.addTab(w_core, get_icon("log", "#34d399"), tr("tab_core_logcat", lang))

        # ---- Tab 2: Crash Logs ----
        w_crash = QWidget()
        crl = QVBoxLayout(w_crash)
        cr_top = QHBoxLayout()
        crash_path = get_crash_log_path(self.core.storage.data_dir)
        lbl_path = QLabel(f"{tr('tab_crash_logs', lang)}: {crash_path}")
        btn_cr_ref = QPushButton(get_icon("refresh", "#34d399"), f" {tr('btn_refresh', lang)}")
        btn_cr_ref.clicked.connect(self._reload_crash)
        btn_cr_copy = QPushButton(get_icon("copy", "#34d399"), f" {tr('btn_copy', lang)}")
        btn_cr_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.crash_text.toPlainText()))
        btn_cr_open = QPushButton(tr("btn_open_folder", lang))
        btn_cr_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(crash_path.parent))))
        btn_cr_clr = QPushButton(get_icon("trash", "#f87171"), f" {tr('btn_clear', lang)}")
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
        tabs.addTab(w_crash, get_icon("shield_alert", "#f87171"), tr("tab_crash_logs", lang))

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        apply_button_box_i18n(close_box, lang)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)
        self._lang = lang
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
        self.crash_text.setPlainText(txt or tr("lbl_no_crashes", self._lang))
        self.crash_text.verticalScrollBar().setValue(self.crash_text.verticalScrollBar().maximum())


class UpdateCoreAndGfwDialog(QDialog, WorkerMixin):
    def __init__(self, storage: StorageManager, core: CoreManager, assets: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.core = core
        self.assets = assets
        lang = storage.settings.language
        self.setWindowTitle(tr("update_core_title", lang))
        self.resize(560, 400)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("update_core", lang), self))
        root.addLayout(hdr)
        form = QFormLayout()
        self.lbl_app = QLabel(f"v{__version__} ({__repo__})")
        self.lbl_xray = QLabel("...")
        self.lbl_latest = QLabel("—")

        self.cb_isp = QComboBox()
        for code, data in ISP_PRESETS.items():
            self.cb_isp.addItem(str(data["name"]), code)
        idx = self.cb_isp.findData(storage.settings.isp)
        if idx >= 0:
            self.cb_isp.setCurrentIndex(idx)

        form.addRow(tr("lbl_app_version", lang), self.lbl_app)
        form.addRow(tr("lbl_installed_xray", lang), self.lbl_xray)
        form.addRow(tr("lbl_latest_releases", lang), self.lbl_latest)
        form.addRow(tr("lbl_isp_frag_preset", lang), self.cb_isp)
        root.addLayout(form)

        prog_row = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        prog_row.addWidget(self.spinner)
        prog_row.addWidget(self.progress, 1)
        root.addLayout(prog_row)

        self.lbl_status = QLabel(tr("lbl_ready", lang))
        root.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        self.btn_check = QPushButton(get_icon("refresh", "#34d399"), f" {tr('btn_check_updates', lang)}")
        self.btn_check.clicked.connect(self._check_updates)
        self.btn_dl_xray = QPushButton(get_icon("update", "#ffffff"), f" {tr('btn_dl_xray', lang)}")
        self.btn_dl_xray.setObjectName("primaryBtn")
        self.btn_dl_xray.clicked.connect(self._download_xray)
        btn_apply_isp = QPushButton(get_icon("fragment", "#fbbf24"), f" {tr('btn_apply_isp', lang)}")
        btn_apply_isp.clicked.connect(self._apply_isp)
        btns.addWidget(self.btn_check)
        btns.addWidget(self.btn_dl_xray)
        btns.addWidget(btn_apply_isp)
        root.addLayout(btns)

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        apply_button_box_i18n(close_box, lang)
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
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self._lang = lang
        self.setWindowTitle(f"{tr('about_title', lang)} — {tr('app_title', lang)}")
        self.resize(580, 480)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("about", lang), self))
        root.addLayout(hdr)
        logo_path = get_bundled_assets_dir() / "mahsa_logo.png"
        if logo_path.exists():
            lbl_logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
            pix = QPixmap(str(logo_path))
            lbl_logo.setPixmap(pix.scaledToHeight(96, Qt.TransformationMode.SmoothTransformation))
            root.addWidget(lbl_logo)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        w_about = QTextBrowser()
        w_about.setOpenExternalLinks(True)
        w_about.setHtml(tr("about_html", lang).format(app_name=__app_name__, version=__version__, repo=__repo__))
        tabs.addTab(w_about, tr("about_tab_about", lang))

        w_ann = QWidget()
        al = QVBoxLayout(w_ann)
        self.ann_browser = QTextBrowser()
        self.ann_browser.setHtml(tr("about_ann_placeholder", lang))
        btn_load = QPushButton(get_icon("refresh", "#34d399"), f" {tr('about_btn_load_ann', lang)}")
        btn_load.clicked.connect(self._load_ann)
        al.addWidget(self.ann_browser, 1)
        al.addWidget(btn_load)
        tabs.addTab(w_ann, tr("about_tab_ann", lang))

        w_priv = QTextBrowser()
        w_priv.setPlainText(tr("about_privacy_text", lang))
        tabs.addTab(w_priv, tr("about_tab_privacy", lang))

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        apply_button_box_i18n(close_box, lang)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _load_ann(self) -> None:
        self.ann_browser.setHtml(tr("about_ann_loading", self._lang))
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
