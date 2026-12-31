"""QR Code Share / Export dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from mahsa.services.qr_utils import generate_qr_png_bytes, save_qr_png


class QRShareDialog(QDialog):
    def __init__(self, title: str, uri_text: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Share — {title}")
        self.resize(440, 520)
        self.uri_text = uri_text

        layout = QVBoxLayout(self)
        self.qr_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        try:
            png = generate_qr_png_bytes(uri_text)
            pix = QPixmap()
            pix.loadFromData(png, "PNG")
            self.qr_label.setPixmap(pix.scaled(260, 260, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        except Exception as exc:
            self.qr_label.setText(f"QR Error: {exc}")
        layout.addWidget(self.qr_label)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText(uri_text)
        self.text_edit.setReadOnly(True)
        self.text_edit.setMaximumHeight(120)
        layout.addWidget(self.text_edit)

        btns = QHBoxLayout()
        btn_copy = QPushButton("Copy URI")
        btn_copy.setObjectName("primaryBtn")
        btn_copy.clicked.connect(self._copy)
        btn_save = QPushButton("Save QR PNG")
        btn_save.clicked.connect(self._save_png)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_copy)
        btns.addWidget(btn_save)
        btns.addWidget(btn_close)
        layout.addLayout(btns)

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
