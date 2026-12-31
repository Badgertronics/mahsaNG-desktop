"""Get Free Configs, Rotating Configs, EMS/Tunnel & Chain, and Donate Config Dialogs."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mahsa.constants import DEFAULT_FREE_CONFIG_SOURCES, ISP_PRESETS
from mahsa.models import RotatingConfigSettings, ServerProfile
from mahsa.parsers.uri_parser import export_uri, parse_uri
from mahsa.services.free_configs import ensure_free_subscription, fetch_free_configs
from mahsa.storage import StorageManager
from mahsa.ui.workers import FunctionWorker


class FreeAndRotatingDialog(QDialog):
    def __init__(self, storage: StorageManager, *, rotate_now_cb=None, http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.rotate_now_cb = rotate_now_cb
        self.http_proxy_port = http_proxy_port
        self.imported_count = 0
        self._worker: FunctionWorker | None = None

        self.setWindowTitle("Free Configs & Rotating Configs")
        self.resize(560, 520)

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- Tab 1: Get Free Configs ----
        t_free = QWidget()
        fl = QVBoxLayout(t_free)
        note = QLabel(
            "Fetch free community V2Ray/Xray configs (or plug in a custom Mahsa-compatible endpoint). "
            "Note: Official encrypted mahsaserver.com feeds use closed-source Android client keys, so public "
            "open-source pools and custom endpoints are used here."
        )
        note.setWordWrap(True)
        fl.addWidget(note)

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
        self.sp_max.setRange(5, 300)
        self.sp_max.setValue(40)

        default_urls = "\n".join(s["url"] for s in DEFAULT_FREE_CONFIG_SOURCES if s.get("url"))
        if storage.settings.remote_config_url:
            default_urls = storage.settings.remote_config_url + "\n" + default_urls
        self.ed_urls = QPlainTextEdit(default_urls)
        self.ed_urls.setMaximumHeight(110)

        form.addRow("Your ISP:", self.cb_isp)
        form.addRow("Max Configs:", self.sp_max)
        form.addRow("", self.chk_apply_frag)
        form.addRow("Source URLs (1/line):", self.ed_urls)
        fl.addLayout(form)

        self.lbl_free_status = QLabel("")
        fl.addWidget(self.lbl_free_status)

        self.btn_fetch = QPushButton("Fetch & Import Free Configs")
        self.btn_fetch.setObjectName("primaryBtn")
        self.btn_fetch.clicked.connect(self._fetch_free)
        fl.addWidget(self.btn_fetch)
        fl.addStretch(1)
        tabs.addTab(t_free, "Get Free Configs")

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

        rform.addRow("", self.chk_rot_en)
        rform.addRow("Server Pool:", self.cb_pool)
        rform.addRow("Scheduled Rotation:", self.sp_interval)
        rform.addRow("", self.chk_failover)
        rform.addRow("Health Check Interval:", self.sp_check_sec)
        rform.addRow("Failures Before Switch:", self.sp_max_fail)
        rl.addLayout(rform)

        rbtns = QHBoxLayout()
        btn_save_rot = QPushButton("Save Rotation Settings")
        btn_save_rot.setObjectName("primaryBtn")
        btn_save_rot.clicked.connect(self._save_rotation)
        btn_rot_now = QPushButton("Rotate Server Now")
        btn_rot_now.clicked.connect(self._rotate_now)
        rbtns.addWidget(btn_save_rot)
        rbtns.addWidget(btn_rot_now)
        rl.addLayout(rbtns)
        rl.addStretch(1)
        tabs.addTab(t_rot, "Rotating Configs")

        close_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_box.rejected.connect(self.accept)
        root.addWidget(close_box)

    def _fetch_free(self) -> None:
        urls = [u.strip() for u in self.ed_urls.toPlainText().splitlines() if u.strip()]
        if not urls:
            QMessageBox.warning(self, "No URLs", "Enter at least one config source URL.")
            return
        self.btn_fetch.setEnabled(False)
        self.lbl_free_status.setText("Fetching free configs...")
        isp = str(self.cb_isp.currentData() or "mci")
        self.storage.settings.isp = isp
        self.storage.save_settings()

        self._worker = FunctionWorker(
            fetch_free_configs,
            urls,
            isp=isp,
            apply_isp_fragment=self.chk_apply_frag.isChecked(),
            max_configs=self.sp_max.value(),
            http_proxy_port=self.http_proxy_port,
        )
        self._worker.finished_result.connect(self._on_fetch_done)
        self._worker.failed.connect(self._on_fetch_err)
        self._worker.start()

    def _on_fetch_done(self, profiles: list[ServerProfile]) -> None:
        self.btn_fetch.setEnabled(True)
        if not profiles:
            self.lbl_free_status.setText("No valid configs fetched from sources.")
            return
        sub = ensure_free_subscription(self.storage)
        count = self.storage.replace_subscription_servers(sub.id, profiles)
        self.imported_count = count
        self.lbl_free_status.setText(f"Imported {count} free configs into '{sub.remarks}'!")

    def _on_fetch_err(self, err: str) -> None:
        self.btn_fetch.setEnabled(True)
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
        QMessageBox.information(self, "Saved", "Rotating Configs settings saved.")

    def _rotate_now(self) -> None:
        if self.rotate_now_cb:
            self.rotate_now_cb()


class DonateConfigDialog(QDialog):
    def __init__(self, selected: ServerProfile | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Donate Config — Share Bandwidth")
        self.resize(500, 380)

        root = QVBoxLayout(self)
        lbl = QLabel(
            "Validate and prepare a V2Ray/Xray config to donate to community pools or MahsaNet.\n"
            "Paste a config URI below (or use your currently selected server) to validate and copy."
        )
        lbl.setWordWrap(True)
        root.addWidget(lbl)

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
        btn_copy = QPushButton("Copy Shareable Link")
        btn_copy.clicked.connect(self._copy)
        btn_close = QPushButton("Close")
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
