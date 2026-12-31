"""Subscription Group Manager & Config Filter Dialogs."""

from __future__ import annotations

import time

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from mahsa.constants import ProtocolType
from mahsa.i18n import apply_button_box_i18n, tr, tr_help
from mahsa.models import SubscriptionItem
from mahsa.services.subscriptions import update_subscription
from mahsa.storage import StorageManager
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help
from mahsa.ui.workers import WorkerMixin


class SubEditDialog(QDialog):
    def __init__(self, sub: SubscriptionItem | None = None, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.sub = sub or SubscriptionItem()
        self.setWindowTitle(tr("dlg_sub_edit_title", lang))
        self.resize(460, 260)

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_remarks = QLineEdit(self.sub.remarks)
        self.ed_url = QLineEdit(self.sub.url)
        self.ed_url.setPlaceholderText("https://example.com/sub.txt")
        self.ed_filter = QLineEdit(self.sub.filter_regex)
        self.ed_filter.setPlaceholderText("Optional regex filter (e.g. Germany|US)")
        self.sp_auto = QSpinBox()
        self.sp_auto.setRange(0, 10080)
        self.sp_auto.setValue(int(self.sub.auto_update_minutes or 0))
        self.sp_auto.setSuffix(" min (0 = manual)")
        self.chk_enabled = QCheckBox("Enabled")
        self.chk_enabled.setChecked(self.sub.enabled)

        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        form.addRow("Remarks:", self.ed_remarks)
        form.addRow("Subscription URL:", with_help(self.ed_url, tr_help("subscriptions", lang), self))
        form.addRow("Filter Regex:", with_help(self.ed_filter, tr_help("subscriptions", lang), self))
        form.addRow("Auto-Update:", with_help(self.sp_auto, tr_help("subscriptions", lang), self))
        form.addRow("", self.chk_enabled)
        root.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(btns, lang)
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _on_save(self) -> None:
        self.sub.remarks = self.ed_remarks.text().strip() or "Subscription"
        self.sub.url = self.ed_url.text().strip()
        self.sub.filter_regex = self.ed_filter.text().strip()
        self.sub.auto_update_minutes = self.sp_auto.value()
        self.sub.enabled = self.chk_enabled.isChecked()
        self.accept()


class SubscriptionManagerDialog(QDialog, WorkerMixin):
    def __init__(self, storage: StorageManager, *, http_proxy_port: int | None = None, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.http_proxy_port = http_proxy_port
        self.changed = False

        lang = storage.settings.language
        self.setWindowTitle(tr("dlg_subs_title", lang))
        self.resize(680, 440)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addStretch(1)
        hdr.addWidget(HelpBadge(tr_help("subscriptions", storage.settings.language), self))
        root.addLayout(hdr)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Remarks", "URL", "Enabled", "Last Updated"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        self.lbl_status = QLabel("")
        root.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        btn_add = QPushButton("+ Add")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._add)
        btn_edit = QPushButton("Edit")
        btn_edit.clicked.connect(self._edit)
        btn_upd = QPushButton("Update Selected")
        btn_upd.clicked.connect(self._update_selected)
        btn_del = QPushButton("Delete")
        btn_del.setObjectName("dangerBtn")
        btn_del.clicked.connect(self._delete)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        for b in (btn_add, btn_edit, btn_upd, btn_del, btn_close):
            btns.addWidget(b)
        root.addLayout(btns)
        self._refresh()

    def _refresh(self) -> None:
        subs = self.storage.subscriptions
        self.table.setRowCount(len(subs))
        for r, s in enumerate(subs):
            self.table.setItem(r, 0, QTableWidgetItem(s.remarks))
            self.table.setItem(r, 1, QTableWidgetItem(s.url or "(Local / Free Pool)"))
            self.table.setItem(r, 2, QTableWidgetItem("Yes" if s.enabled else "No"))
            ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(s.last_updated / 1000)) if s.last_updated else "Never"
            self.table.setItem(r, 3, QTableWidgetItem(ts))

    def _add(self) -> None:
        dlg = SubEditDialog(None, self)
        if dlg.exec():
            self.storage.add_subscription(dlg.sub)
            self.changed = True
            self._refresh()

    def _edit(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.storage.subscriptions):
            sub = self.storage.subscriptions[row]
            dlg = SubEditDialog(sub, self)
            if dlg.exec():
                self.storage.update_subscription(dlg.sub)
                self.changed = True
                self._refresh()

    def _update_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self.storage.subscriptions):
            return
        sub = self.storage.subscriptions[row]
        self.lbl_status.setText(f"Updating {sub.remarks}...")
        self.run_bg(
            update_subscription,
            self.storage,
            sub,
            http_proxy_port=self.http_proxy_port,
            on_ok=lambda n: (setattr(self, "changed", True), self.lbl_status.setText(f"Updated {sub.remarks}: {n} configs."), self._refresh()),
            on_err=lambda e: QMessageBox.warning(self, "Update Error", e),
        )

    def _delete(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.storage.subscriptions):
            sub = self.storage.subscriptions[row]
            self.storage.delete_subscription(sub.id, remove_servers=True)
            self.changed = True
            self._refresh()

    def closeEvent(self, event) -> None:
        self.detach_all_workers()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self.detach_all_workers()
        super().done(r)


class ConfigFilterDialog(QDialog):
    def __init__(self, active_protocols: set[str], only_ok: bool, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_filter_title", lang))
        self.resize(360, 460)
        self.selected_protocols: set[str] = set(active_protocols)
        self.only_tested_ok: bool = only_ok

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("Show Protocols (leave all unchecked for All):"), 1)
        hdr.addWidget(HelpBadge(tr_help("config_filter", lang), self))
        root.addLayout(hdr)
        self.checks: dict[str, QCheckBox] = {}
        for proto in ProtocolType:
            cb = QCheckBox(proto.label)
            cb.setChecked(proto.value in active_protocols)
            self.checks[proto.value] = cb
            root.addWidget(cb)

        self.chk_only_ok = QCheckBox("Only show servers with valid ping (> 0 ms)")
        self.chk_only_ok.setChecked(only_ok)
        root.addWidget(self.chk_only_ok)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Reset | QDialogButtonBox.StandardButton.Cancel)
        apply_button_box_i18n(btns, lang)
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Reset).clicked.connect(self._reset)
        root.addWidget(btns)

    def _reset(self) -> None:
        for cb in self.checks.values():
            cb.setChecked(False)
        self.chk_only_ok.setChecked(False)

    def _on_ok(self) -> None:
        self.selected_protocols = {k for k, cb in self.checks.items() if cb.isChecked()}
        self.only_tested_ok = self.chk_only_ok.isChecked()
        self.accept()
