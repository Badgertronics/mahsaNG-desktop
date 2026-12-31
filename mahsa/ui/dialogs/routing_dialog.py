"""Routing Rules, Geo Assets Manager, and Per-App / Process Split Tunneling Dialogs."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mahsa.constants import DomainStrategy, RoutingMode
from mahsa.core.assets_manager import AssetsManager
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.storage import StorageManager
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class RoutingAndPerAppDialog(QDialog):
    def __init__(self, storage: StorageManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        lang = storage.settings.language
        self.setWindowTitle(tr("dlg_routing_title", lang))
        self.resize(620, 560)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("routing", storage.settings.language), self))
        root.addLayout(hdr)
        top = QFormLayout()
        self.cb_mode = QComboBox()
        self.cb_mode.addItem("Global Proxy", RoutingMode.GLOBAL_PROXY.value)
        self.cb_mode.addItem("Bypass LAN", RoutingMode.BYPASS_LAN.value)
        self.cb_mode.addItem("Bypass Mainland / Iran", RoutingMode.BYPASS_MAINLAND.value)
        self.cb_mode.addItem("Bypass LAN & Mainland / Iran", RoutingMode.BYPASS_LAN_MAINLAND.value)
        self.cb_mode.addItem("Global Direct", RoutingMode.GLOBAL_DIRECT.value)
        idx = self.cb_mode.findData(storage.routing.routing_mode)
        if idx >= 0:
            self.cb_mode.setCurrentIndex(idx)

        self.cb_strategy = QComboBox()
        for ds in DomainStrategy:
            self.cb_strategy.addItem(ds.value, ds.value)
        sidx = self.cb_strategy.findData(storage.routing.domain_strategy)
        if sidx >= 0:
            self.cb_strategy.setCurrentIndex(sidx)

        self.chk_ads = QCheckBox("Enable Ads Blocker (geosite:category-ads-all)")
        self.chk_ads.setChecked(storage.routing.ads_block_enabled)
        self.chk_mal = QCheckBox("Block Malicious Links & Poisoned IPs (10.10.34.34-36)")
        self.chk_mal.setChecked(storage.routing.malicious_block_enabled)

        lang = storage.settings.language
        top.addRow("Routing Mode:", with_help(self.cb_mode, tr_help("opt_route_mode", lang), self))
        top.addRow("Domain Strategy:", with_help(self.cb_strategy, tr_help("opt_route_strategy", lang), self))
        top.addRow("", with_help(self.chk_ads, tr_help("opt_ads_block", lang), self))
        top.addRow("", with_help(self.chk_mal, tr_help("opt_malicious_block", lang), self))
        root.addLayout(top)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        self.ed_proxy = QPlainTextEdit("\n".join(storage.routing.proxy_rules))
        self.ed_direct = QPlainTextEdit("\n".join(storage.routing.direct_rules))
        self.ed_block = QPlainTextEdit("\n".join(storage.routing.block_rules))
        tabs.addTab(self.ed_proxy, tr("tab_proxy_rules", lang))
        tabs.addTab(self.ed_direct, tr("tab_direct_rules", lang))
        tabs.addTab(self.ed_block, tr("tab_block_rules", lang))

        # Per-App / Process tab
        per_w = QWidget()
        pl = QVBoxLayout(per_w)
        self.chk_per_app = QCheckBox("Enable Per-App / Process Split Tunneling")
        self.chk_per_app.setChecked(storage.routing.per_app_enabled)
        self.chk_bypass_mode = QCheckBox("Bypass listed executables (unchecked = proxy ONLY listed)")
        self.chk_bypass_mode.setChecked(storage.routing.bypass_apps_mode)
        pl.addWidget(with_help(self.chk_per_app, tr_help("opt_route_perapp", lang), self))
        pl.addWidget(with_help(self.chk_bypass_mode, tr_help("opt_route_perapp", lang), self))
        pl.addWidget(QLabel("Process / Executable names (one per line, e.g. chrome.exe, firefox, telegram):"))
        self.ed_apps = QPlainTextEdit("\n".join(storage.routing.per_app_list))
        pl.addWidget(self.ed_apps, 1)
        tabs.addTab(per_w, tr("tab_per_app", lang))

        preset_row = QHBoxLayout()
        btn_ir = QPushButton("Load Iran GFW Direct/Block Presets")
        btn_ir.clicked.connect(self._load_ir_presets)
        preset_row.addWidget(btn_ir)
        preset_row.addStretch(1)
        root.addLayout(preset_row)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(btns, lang)
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _load_ir_presets(self) -> None:
        self.ed_direct.setPlainText(
            "\n".join(["regexp:.*\\.ir$", "domain:ir", "geosite:category-ir", "geoip:ir", "geoip:private", "geosite:private"])
        )
        self.ed_block.setPlainText(
            "\n".join(["geosite:category-ads-all", "10.10.34.34", "10.10.34.35", "10.10.34.36"])
        )

    def _on_save(self) -> None:
        r = self.storage.routing
        r.routing_mode = str(self.cb_mode.currentData())
        r.domain_strategy = str(self.cb_strategy.currentData())
        r.ads_block_enabled = self.chk_ads.isChecked()
        r.malicious_block_enabled = self.chk_mal.isChecked()
        r.proxy_rules = [ln.strip() for ln in self.ed_proxy.toPlainText().splitlines() if ln.strip()]
        r.direct_rules = [ln.strip() for ln in self.ed_direct.toPlainText().splitlines() if ln.strip()]
        r.block_rules = [ln.strip() for ln in self.ed_block.toPlainText().splitlines() if ln.strip()]
        r.per_app_enabled = self.chk_per_app.isChecked()
        r.bypass_apps_mode = self.chk_bypass_mode.isChecked()
        r.per_app_list = [ln.strip() for ln in self.ed_apps.toPlainText().splitlines() if ln.strip()]
        self.storage.save_routing()
        self.accept()


class GeoAssetsDialog(QDialog, WorkerMixin):
    def __init__(self, assets_mgr: AssetsManager, parent=None) -> None:
        super().__init__(parent)
        self.assets_mgr = assets_mgr
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_geo_title", lang))
        self.resize(620, 420)

        root = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["File", "Status", "Size", "Modified"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        prog_row = QHBoxLayout()
        self.spinner = SpinnerWidget(18, "#34d399", self)
        self.progress = QProgressBar()
        prog_row.addWidget(self.spinner)
        prog_row.addWidget(self.progress, 1)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        prog_row.addWidget(HelpBadge(tr_help("geo_assets", lang), self))
        root.addLayout(prog_row)

        self.lbl_status = QLabel("Manage geoip.dat, geosite.dat, geoip_c4u.dat, and geosite_c4u.dat.")
        root.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        btn_dl = QPushButton("Download / Update Selected")
        btn_dl.setObjectName("primaryBtn")
        btn_dl.clicked.connect(self._download_selected)
        btn_dl_all = QPushButton("Update All Geo Files")
        btn_dl_all.clicked.connect(self._download_all)
        btn_imp = QPushButton("Import Local .dat")
        btn_imp.clicked.connect(self._import_local)
        btn_del = QPushButton("Delete Selected")
        btn_del.clicked.connect(self._delete_selected)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        for b in (btn_dl, btn_dl_all, btn_imp, btn_del, btn_close):
            btns.addWidget(b)
        root.addLayout(btns)
        self._refresh()

    def _refresh(self) -> None:
        self._items = self.assets_mgr.list_geo_assets()
        self.table.setRowCount(len(self._items))
        for r, item in enumerate(self._items):
            self.table.setItem(r, 0, QTableWidgetItem(item.name))
            self.table.setItem(r, 1, QTableWidgetItem("Installed" if item.exists else "Missing"))
            self.table.setItem(r, 2, QTableWidgetItem(f"{item.size_bytes // 1024} KB" if item.exists else "—"))
            self.table.setItem(r, 3, QTableWidgetItem(item.modified_str))

    def _download_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._items):
            return
        name = self._items[row].name
        self.spinner.start()
        self.progress.setValue(0)
        self.lbl_status.setText(f"Downloading {name}...")
        self.run_bg(
            self.assets_mgr.download_geo_asset,
            name,
            pass_progress=True,
            on_progress=lambda p, m: (self.progress.setValue(p), self.lbl_status.setText(m)),
            on_ok=lambda _p: (self.spinner.stop(), self.progress.setValue(100), self.lbl_status.setText(f"Updated {name}"), self._refresh()),
            on_err=lambda e: (self.spinner.stop(), QMessageBox.warning(self, "Download Error", e)),
        )

    def _download_all(self) -> None:
        self.spinner.start()
        self.progress.setValue(0)
        self.lbl_status.setText("Updating all geoip/geosite assets...")

        def _all(progress_cb=None) -> None:
            names = ("geoip.dat", "geosite.dat", "geoip_c4u.dat", "geosite_c4u.dat")
            for idx, name in enumerate(names):
                self.assets_mgr.download_geo_asset(
                    name,
                    progress_cb=(lambda p, m, i=idx: progress_cb(int((i * 100 + p) / len(names)), m)) if progress_cb else None,
                )

        self.run_bg(
            _all,
            pass_progress=True,
            on_progress=lambda p, m: (self.progress.setValue(p), self.lbl_status.setText(m)),
            on_ok=lambda _: (self.spinner.stop(), self.progress.setValue(100), self.lbl_status.setText("All geo assets updated!"), self._refresh()),
            on_err=lambda e: (self.spinner.stop(), QMessageBox.warning(self, "Download Error", e)),
        )

    def _import_local(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Geo Asset", "", "Geo Data (*.dat);;All Files (*)")
        if path:
            self.assets_mgr.import_custom_asset(path)
            self._refresh()

    def _delete_selected(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._items):
            self.assets_mgr.delete_asset(self._items[row].name)
            self._refresh()

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)
