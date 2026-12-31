"""Crisp, resizable QR Code Share / Export dialog with pixel-sharp FastTransformation scaling."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from mahsa.i18n import tr, tr_help
from mahsa.services.qr_utils import compact_qr_payload, generate_qr_png_bytes, save_qr_png
from mahsa.ui.widgets.modern_controls import HelpBadge


class QRShareDialog(QDialog):
    def __init__(self, title: str, uri_text: str, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self.setWindowTitle(tr("dlg_qr_title", lang).format(title=title))
        self.setMinimumSize(460, 560)
        self.resize(560, 680)
        self.uri_text = uri_text
        self._qr_pixmap: QPixmap | None = None

        compact = compact_qr_payload(uri_text)
        raw_bytes = len(uri_text.encode("utf-8"))
        compact_bytes = len(compact.encode("utf-8"))

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        hdr = QHBoxLayout()
        size_note = (
            f"QR Payload: {compact_bytes:,} bytes (minified from {raw_bytes:,})"
            if compact_bytes < raw_bytes
            else f"QR Payload: {compact_bytes:,} bytes"
        )
        lbl_info = QLabel(size_note)
        lbl_info.setStyleSheet("color: #94a3b8; font-size: 12px;")
        hdr.addWidget(lbl_info, 1)
        hdr.addWidget(HelpBadge(tr_help("qr_share", lang), self))
        layout.addLayout(hdr)

        self.qr_frame = QFrame()
        self.qr_frame.setStyleSheet("background-color: #ffffff; border-radius: 12px; padding: 12px;")
        qr_fl = QVBoxLayout(self.qr_frame)
        qr_fl.setContentsMargins(12, 12, 12, 12)
        self.qr_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setStyleSheet("background-color: #ffffff; color: #0f172a;")
        self.qr_label.setWordWrap(True)
        qr_fl.addWidget(self.qr_label, 1)
        layout.addWidget(self.qr_frame, 1)

        try:
            png = generate_qr_png_bytes(uri_text)
            pix = QPixmap()
            pix.loadFromData(png, "PNG")
            self._qr_pixmap = pix
            self._update_qr_pixmap()
        except Exception as exc:
            self.qr_label.setText(f"QR Error: {exc}")

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText(uri_text)
        self.text_edit.setReadOnly(True)
        self.text_edit.setMaximumHeight(110)
        layout.addWidget(self.text_edit)

        btns = QHBoxLayout()
        btn_copy = QPushButton(tr("btn_copy_uri", lang))
        btn_copy.setObjectName("primaryBtn")
        btn_copy.clicked.connect(self._copy)
        btn_save = QPushButton(tr("btn_save_qr", lang))
        btn_save.clicked.connect(self._save_png)
        btn_close = QPushButton(tr("btn_close", lang))
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_copy)
        btns.addWidget(btn_save)
        btns.addWidget(btn_close)
        layout.addLayout(btns)

    def _update_qr_pixmap(self) -> None:
        if self._qr_pixmap is None or self._qr_pixmap.isNull():
            return
        avail = min(max(380, self.width() - 72), max(380, self.height() - 250))
        scaled = self._qr_pixmap.scaled(
            avail,
            avail,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        self.qr_label.setPixmap(scaled)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_qr_pixmap()

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.uri_text)
        QMessageBox.information(self, "Copied", "Config URI copied to clipboard.")

    def _save_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save QR Code", "mahsang_qr.png", "PNG Images (*.png)")
        if path:
            try:
                save_qr_png(self.uri_text, path)
                QMessageBox.information(self, "Saved", f"QR code saved to {path}")
            except Exception as exc:
                QMessageBox.warning(self, "Error", str(exc))
