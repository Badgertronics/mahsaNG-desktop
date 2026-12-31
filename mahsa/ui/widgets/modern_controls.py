"""Modern UI controls: ToggleSwitch, hover HelpBadge (?), and dismissible UpdateBanner."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class ToggleSwitch(QCheckBox):
    """Sleek modern pill toggle switch replacing standard checkboxes."""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(26)

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        tw = fm.horizontalAdvance(self.text()) + 48 if self.text() else 38
        return QSize(tw, 26)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track_w, track_h = 34, 18
        y = (self.height() - track_h) / 2
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        track_x = (self.width() - track_w - 2) if rtl else 2

        checked = self.isChecked()
        track_color = QColor("#10b981") if checked else QColor("#334155")
        if not self.isEnabled():
            track_color = QColor("#1e293b")

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(track_x, y, track_w, track_h), track_h / 2, track_h / 2)

        knob_d = 14
        knob_x = (track_x + track_w - knob_d - 2) if checked else (track_x + 2)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(knob_x, y + 2, knob_d, knob_d))

        if self.text():
            painter.setPen(self.palette().windowText().color())
            if rtl:
                text_rect = QRectF(0, 0, track_x - 8, self.height())
                align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            else:
                text_rect = QRectF(track_x + track_w + 8, 0, self.width() - track_x - track_w - 8, self.height())
                align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            painter.drawText(text_rect, align, self.text())
        painter.end()


class HelpBadge(QLabel):
    """Crisp circular '?' badge displaying a rich hover tooltip explaining any section/control."""

    def __init__(self, tooltip_text: str = "", parent=None, size: int = 18) -> None:
        super().__init__("?", parent)
        self.setObjectName("helpBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(size, size)
        if size != 18:
            radius = size // 2
            self.setStyleSheet(f"border-radius: {radius}px; font-size: 10px;")
        self.setCursor(Qt.CursorShape.WhatsThisCursor)
        self.set_help_text(tooltip_text)

    def set_help_text(self, text: str) -> None:
        if text:
            self.setToolTip(f"<div style='max-width:290px; line-height:1.45;'>{text}</div>")
        else:
            self.setToolTip("")


def with_help(widget: QWidget, help_text: str, parent=None, size: int = 16) -> QWidget:
    """Wrap any form widget horizontally with a compact '?' HelpBadge on its right."""
    container = QWidget(parent)
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    layout.addWidget(widget, 1)
    layout.addWidget(HelpBadge(help_text, parent=container, size=size))
    return container


class UpdateBanner(QFrame):
    """Sleek dismissible notification bar when a newer GitHub Release is available."""

    update_clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("updateBanner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 7, 14, 7)
        layout.setSpacing(10)

        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet("font-weight: 600; color: #ecfeff; background: transparent;")
        self.btn_update = QPushButton("Update Now")
        self.btn_update.setObjectName("primaryBtn")
        self.btn_update.setMaximumHeight(26)
        self.btn_update.clicked.connect(self.update_clicked.emit)

        self.btn_dismiss = QPushButton("×")
        self.btn_dismiss.setFixedSize(24, 24)
        self.btn_dismiss.setToolTip("Dismiss")
        self.btn_dismiss.clicked.connect(self.hide)

        layout.addWidget(self.lbl_msg, 1)
        layout.addWidget(self.btn_update)
        layout.addWidget(self.btn_dismiss)
        self.setVisible(False)

    def show_update(self, message: str, btn_text: str = "Update Now") -> None:
        self.lbl_msg.setText(message)
        self.btn_update.setText(btn_text)
        self.setVisible(True)
