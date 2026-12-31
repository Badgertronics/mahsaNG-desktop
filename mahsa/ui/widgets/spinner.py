"""Animated Qt6 SpinnerWidget and LoadingBanner for non-blocking async feedback."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class SpinnerWidget(QWidget):
    """Smooth rotating arc loading spinner."""

    def __init__(self, size: int = 18, color: str = "#34d399", parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self._color = QColor(color)
        self._angle = 0
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._tick)
        self.setVisible(False)

    def _tick(self) -> None:
        self._angle = (self._angle + 24) % 360
        self.update()

    def start(self) -> None:
        self.setVisible(True)
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.setVisible(False)

    def paintEvent(self, event) -> None:
        if not self._timer.isActive():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self._color, 2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        margin = 2.5
        rect = QRectF(margin, margin, self.width() - 2 * margin, self.height() - 2 * margin)
        painter.drawArc(rect, -self._angle * 16, 260 * 16)
        painter.end()


class LoadingBanner(QFrame):
    """Compact animated loading strip with spinner, live message, and optional cancel button."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background-color: #064e3b; border-bottom: 1px solid #10b981; }"
            "QLabel { color: #ecfdf5; font-weight: 600; background: transparent; }"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 5, 12, 5)
        layout.setSpacing(8)
        self.spinner = SpinnerWidget(16, "#34d399", self)
        self.label = QLabel("")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setMaximumHeight(24)
        self.btn_cancel.setVisible(False)
        layout.addWidget(self.spinner)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.btn_cancel)
        self.setVisible(False)

    def show_loading(self, text: str, cancel_cb=None) -> None:
        self.label.setText(text)
        if getattr(self, "_has_cancel_conn", False):
            try:
                self.btn_cancel.clicked.disconnect()
            except Exception:
                pass
            self._has_cancel_conn = False
        if cancel_cb:
            self.btn_cancel.setVisible(True)
            self.btn_cancel.clicked.connect(cancel_cb)
            self._has_cancel_conn = True
        else:
            self.btn_cancel.setVisible(False)
        self.setVisible(True)
        self.spinner.start()

    def update_text(self, text: str) -> None:
        self.label.setText(text)

    def hide_loading(self) -> None:
        self.spinner.stop()
        self.setVisible(False)
