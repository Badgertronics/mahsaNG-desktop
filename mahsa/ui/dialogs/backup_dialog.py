"""Password-protected Config Backup & Restore Dialog (matching activity_config_backup.xml)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from mahsa.backup import BackupError, export_backup, restore_backup
from mahsa.i18n import tr_help
from mahsa.storage import StorageManager
from mahsa.ui.widgets.modern_controls import HelpBadge, with_help


class BackupRestoreDialog(QDialog):
    def __init__(self, storage: StorageManager, parent=None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.restored = False
        self.setWindowTitle("Config Backup & Restore")
        self.resize(460, 260)

        root = QVBoxLayout(self)
        hdr = QHBoxLayout()
        info = QLabel(
            "Back up all servers, subscriptions, settings, routing rules, and Internal WARP profile "
            "into a single file. Optionally enter a password to encrypt with AES-256-GCM."
        )
        info.setWordWrap(True)
        hdr.addWidget(info, 1)
        hdr.addWidget(HelpBadge(tr_help("backup", storage.settings.language), self))
        root.addLayout(hdr)

        form = QFormLayout()
        self.ed_password = QLineEdit()
        self.ed_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.ed_password.setPlaceholderText("Optional encryption password")
        self.chk_merge = QCheckBox("Merge on restore (keep existing servers instead of replacing)")
        lang = storage.settings.language
        form.addRow("Password:", with_help(self.ed_password, tr_help("opt_bak_pass", lang), self))
        form.addRow("", with_help(self.chk_merge, tr_help("opt_bak_merge", lang), self))
        root.addLayout(form)

        row = QHBoxLayout()
        btn_backup = QPushButton("Export Backup (.mahsabak)")
        btn_backup.setObjectName("primaryBtn")
        btn_backup.clicked.connect(self._do_backup)
        btn_restore = QPushButton("Restore from Backup")
        btn_restore.clicked.connect(self._do_restore)
        row.addWidget(btn_backup)
        row.addWidget(btn_restore)
        root.addLayout(row)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btns.rejected.connect(self.accept)
        root.addWidget(btns)

    def _do_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save MahsaNG Backup", "mahsang_backup.mahsabak", "MahsaNG Backup (*.mahsabak *.json)")
        if not path:
            return
        try:
            export_backup(self.storage, path, password=self.ed_password.text())
            QMessageBox.information(self, "Backup Saved", f"Backup successfully saved to:\n{path}")
        except BackupError as exc:
            QMessageBox.warning(self, "Backup Error", str(exc))

    def _do_restore(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Restore MahsaNG Backup", "", "MahsaNG Backup (*.mahsabak *.json);;All Files (*)")
        if not path:
            return
        try:
            counts = restore_backup(self.storage, path, password=self.ed_password.text(), merge=self.chk_merge.isChecked())
            self.restored = True
            QMessageBox.information(
                self,
                "Restore Complete",
                f"Restored {counts['servers']} servers and {counts['subscriptions']} subscriptions.",
            )
        except BackupError as exc:
            QMessageBox.warning(self, "Restore Error", str(exc))
