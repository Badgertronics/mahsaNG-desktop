"""Get Free Configs (unlimited + 12 live sources + live MainWindow sync), Rotating Configs, and Donate Config Dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mahsa.constants import DEFAULT_FREE_CONFIG_SOURCES, ISP_PRESETS
from mahsa.i18n import tr, tr_help
from mahsa.models import RotatingConfigSettings, ServerProfile
from mahsa.parsers.uri_parser import export_uri, parse_uri
from mahsa.services.free_configs import ensure_free_subscription, fetch_free_configs
from mahsa.storage import StorageManager
from mahsa.ui.icons import get_icon
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class FreeAndRotatingDialog(QDialog, WorkerMixin):
    configs_updated = Signal(int)

    def __init__(self, storage: StorageManager, *, rotate_now_cb=None, http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.rotate_now_cb = rotate_now_cb
        self.http_proxy_port = http_proxy_port
        self.imported_count = 0

        lang = storage.settings.language
        self.setWindowTitle(tr("dlg_free_title", lang))
        self.resize(620, 580)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("free_configs", lang), self))
        root.addLayout(hdr)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- Tab 1: Get Free Configs ----
        t_free = QWidget()
        fl = QVBoxLayout(t_free)

        form = QFormLayout()
        self.cb_isp = QComboBox()
        for code, data in ISP_PRESETS.items():
            self.cb_isp.addItem(str(data["name"]), code)
        idx = self.cb_isp.findData(storage.settings.isp)
        if idx >= 0:
            self.cb_isp.setCurrentIndex(idx)

        self.chk_apply_frag = QCheckBox("Auto-apply ISP TLS Fragment to fetched configs")
        self.chk_apply_frag.setChecked(True)

        self.sp_max = QSpinBox()
        self.sp_max.setRange(0, 100000)
        self.sp_max.setSpecialValueText("Unlimited (All)")
        self.sp_max.setValue(0)

        lang = storage.settings.language
        form.addRow("ISP Preset:", with_help(self.cb_isp, tr_help("opt_set_isp", lang), self))
        form.addRow("Max Configs:", with_help(self.sp_max, tr_help("opt_free_max", lang), self))
        form.addRow("", with_help(self.chk_apply_frag, tr_help("opt_free_autofrag", lang), self))
        fl.addLayout(form)

        fl.addWidget(QLabel("Built-in Live GitHub Free Config Sources (check/uncheck):"))
        self.sources_list = QListWidget()
        self.sources_list.setMaximumHeight(165)
        for src in DEFAULT_FREE_CONFIG_SOURCES:
            item = QListWidgetItem(f"{src['name']} — {src['url']}")
            item.setData(256, src["url"])
            item.setCheckState(Qt.CheckState.Checked if src.get("enabled") else Qt.CheckState.Unchecked)
            self.sources_list.addItem(item)
        fl.addWidget(self.sources_list)

        fl.addWidget(QLabel("Extra Custom Subscription / Mahsa Endpoint URLs (1 per line):"))
        self.ed_custom_urls = QPlainTextEdit(storage.settings.remote_config_url or "")
        self.ed_custom_urls.setPlaceholderText("https://example.com/my_sub.txt")
        self.ed_custom_urls.setMaximumHeight(65)
        fl.addWidget(self.ed_custom_urls)

        prog_row = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        prog_row.addWidget(self.spinner)
        prog_row.addWidget(self.progress, 1)
        fl.addLayout(prog_row)

        self.lbl_free_status = QLabel("Ready — fetched configs appear in the main server list immediately.")
        fl.addWidget(self.lbl_free_status)

        self.btn_fetch = QPushButton(get_icon("free", "#ffffff"), f" {tr('btn_fetch_free', lang)}")
        self.btn_fetch.setObjectName("primaryBtn")
        self.btn_fetch.clicked.connect(self._fetch_free)
        fl.addWidget(self.btn_fetch)
        tabs.addTab(t_free, get_icon("free", "#34d399"), tr("tab_free_configs", lang))

        # ---- Tab 2: Rotating Configs ----
        t_rot = QWidget()
        rl = QVBoxLayout(t_rot)
        rot = storage.settings.rotating
        rform = QFormLayout()
        self.chk_rot_en = QCheckBox("Enable Automatic Rotating Configs & Failover")
        self.chk_rot_en.setChecked(rot.enabled)

        self.cb_pool = QComboBox()
        self.cb_pool.addItem("All Servers", "")
        for sub in storage.subscriptions:
            self.cb_pool.addItem(f"Group: {sub.remarks}", sub.id)
        pidx = self.cb_pool.findData(rot.subscription_id)
        if pidx >= 0:
            self.cb_pool.setCurrentIndex(pidx)

        self.sp_interval = QSpinBox()
        self.sp_interval.setRange(0, 1440)
        self.sp_interval.setValue(rot.interval_minutes)
        self.sp_interval.setSuffix(" min (0 = failover only)")

        self.chk_failover = QCheckBox("Auto-failover when connection drops")
        self.chk_failover.setChecked(rot.failover_enabled)
        self.sp_check_sec = QSpinBox()
        self.sp_check_sec.setRange(10, 600)
        self.sp_check_sec.setValue(rot.check_interval_seconds)
        self.sp_check_sec.setSuffix(" sec")
        self.sp_max_fail = QSpinBox()
        self.sp_max_fail.setRange(1, 10)
        self.sp_max_fail.setValue(rot.max_failures)

        rform.addRow("", with_help(self.chk_rot_en, tr_help("opt_rot_enable", lang), self))
        rform.addRow("Server Pool:", with_help(self.cb_pool, tr_help("opt_rot_pool", lang), self))
        rform.addRow("Scheduled Rotation:", with_help(self.sp_interval, tr_help("opt_rot_interval", lang), self))
        rform.addRow("", with_help(self.chk_failover, tr_help("opt_rot_failover", lang), self))
        rform.addRow("Health Check Interval:", with_help(self.sp_check_sec, tr_help("opt_rot_failover", lang), self))
        rform.addRow("Failures Before Switch:", with_help(self.sp_max_fail, tr_help("opt_rot_failover", lang), self))
        rl.addLayout(rform)

        rbtns = QHBoxLayout()
        btn_save_rot = QPushButton(get_icon("refresh", "#ffffff"), f" {tr('btn_save_rot', lang)}")
        btn_save_rot.setObjectName("primaryBtn")
        btn_save_rot.clicked.connect(self._save_rotation)
        btn_rot_now = QPushButton(get_icon("refresh", "#34d399"), " Rotate Server Now")
        btn_rot_now.clicked.connect(self._rotate_now)
        rbtns.addWidget(btn_save_rot)
        rbtns.addWidget(btn_rot_now)
        rl.addLayout(rbtns)
        rl.addStretch(1)
        tabs.addTab(t_rot, get_icon("refresh", "#34d399"), "Rotating Configs")

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _collect_selected_urls(self) -> list[str]:
        urls: list[str] = []
        for i in range(self.sources_list.count()):
            it = self.sources_list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                u = str(it.data(256) or "").strip()
                if u:
                    urls.append(u)
        for ln in self.ed_custom_urls.toPlainText().splitlines():
            if ln.strip():
                urls.append(ln.strip())
        return urls

    def _fetch_free(self) -> None:
        urls = self._collect_selected_urls()
        if not urls:
            QMessageBox.warning(self, "No Sources", "Select at least one source or enter a custom URL.")
            return
        self.btn_fetch.setEnabled(False)
        self.progress.setValue(5)
        self.spinner.start()
        self.lbl_free_status.setText("Fetching free configs...")
        isp = str(self.cb_isp.currentData() or "mci")
        self.storage.settings.isp = isp
        self.storage.save_settings()

        self.run_bg(
            fetch_free_configs,
            urls,
            isp=isp,
            apply_isp_fragment=self.chk_apply_frag.isChecked(),
            max_configs=self.sp_max.value(),
            http_proxy_port=self.http_proxy_port,
            pass_progress=True,
            on_progress=self._on_progress,
            on_ok=self._on_fetch_done,
            on_err=self._on_fetch_err,
        )

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress.setValue(pct)
        self.lbl_free_status.setText(msg)

    def _on_fetch_done(self, profiles: list[ServerProfile]) -> None:
        self.btn_fetch.setEnabled(True)
        self.spinner.stop()
        self.progress.setValue(100)
        if not profiles:
            self.lbl_free_status.setText("No valid configs fetched from selected sources.")
            return
        sub = ensure_free_subscription(self.storage)
        count = self.storage.replace_subscription_servers(sub.id, profiles)
        self.imported_count = count
        self.lbl_free_status.setText(f"Imported {count} configs into '{sub.remarks}' — main list updated live!")
        self.configs_updated.emit(count)

    def _on_fetch_err(self, err: str) -> None:
        self.btn_fetch.setEnabled(True)
        self.spinner.stop()
        self.lbl_free_status.setText(f"Fetch error: {err}")

    def _save_rotation(self) -> None:
        self.storage.settings.rotating = RotatingConfigSettings(
            enabled=self.chk_rot_en.isChecked(),
            subscription_id=str(self.cb_pool.currentData() or ""),
            interval_minutes=self.sp_interval.value(),
            failover_enabled=self.chk_failover.isChecked(),
            check_interval_seconds=self.sp_check_sec.value(),
            max_failures=self.sp_max_fail.value(),
        )
        self.storage.save_settings()
        self.configs_updated.emit(0)
        QMessageBox.information(self, "Saved", "Rotating Configs settings saved.")

    def _rotate_now(self) -> None:
        if self.rotate_now_cb:
            self.rotate_now_cb()

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)


class DonateConfigDialog(QDialog):
    def __init__(self, selected: ServerProfile | None = None, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_donate_title", lang))
        self.resize(500, 380)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        lbl = QLabel(tr("lbl_donate_desc", lang))
        lbl.setWordWrap(True)
        hdr.addWidget(lbl, 1)
        hdr.addWidget(HelpBadge(tr_help("donate", lang), self))
        root.addLayout(hdr)

        self.ed_uri = QPlainTextEdit()
        if selected and selected.protocol != "custom":
            self.ed_uri.setPlainText(export_uri(selected))
        root.addWidget(self.ed_uri, 1)

        self.lbl_result = QLabel("")
        root.addWidget(self.lbl_result)

        btns = QHBoxLayout()
        btn_val = QPushButton("Validate Config")
        btn_val.setObjectName("primaryBtn")
        btn_val.clicked.connect(self._validate)
        btn_copy = QPushButton(get_icon("copy", "#34d399"), " Copy Link")
        btn_copy.clicked.connect(self._copy)
        btn_close = QPushButton(tr("btn_close", lang))
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_val)
        btns.addWidget(btn_copy)
        btns.addWidget(btn_close)
        root.addLayout(btns)

    def _validate(self) -> None:
        prof = parse_uri(self.ed_uri.toPlainText().strip())
        if not prof:
            self.lbl_result.setText("Invalid config URI or JSON.")
        else:
            self.lbl_result.setText(f"Valid {prof.protocol_enum.label} config: {prof.remarks} ({prof.endpoint_display()})")

    def _copy(self) -> None:
        txt = self.ed_uri.toPlainText().strip()
        if txt:
            QApplication.clipboard().setText(txt)
            QMessageBox.information(self, "Copied", "Donation config copied to clipboard.")
