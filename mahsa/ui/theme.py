"""Modern Dark & Light Qt6 QSS themes for MahsaNG Desktop."""

from __future__ import annotations

DARK_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", "Vazirmatn", sans-serif;
    font-size: 13px;
}
QFrame#sidebar {
    background-color: #111827;
    border-right: 1px solid #1e293b;
}
QFrame#toolbarBar {
    background-color: #111827;
    border-bottom: 1px solid #1e293b;
}
QFrame#statusBarFrame {
    background-color: #111827;
    border-top: 1px solid #1e293b;
}
QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #273549;
    border-color: #10b981;
}
QPushButton:pressed {
    background-color: #0f766e;
}
QPushButton:disabled {
    color: #64748b;
    background-color: #1e293b;
    border-color: #1e293b;
}
QPushButton#primaryBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #10b981;
}
QPushButton#dangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#dangerBtn:hover {
    background-color: #ef4444;
}
QPushButton#connectBtn {
    background-color: #10b981;
    color: #042f2e;
    border: none;
    border-radius: 22px;
    padding: 10px 26px;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#connectBtn:hover {
    background-color: #34d399;
}
QPushButton#connectBtn[connected="true"] {
    background-color: #ef4444;
    color: #ffffff;
}
QPushButton#connectBtn[connected="true"]:hover {
    background-color: #f87171;
}
QPushButton#navBtn {
    text-align: left;
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 7px 10px;
    color: #cbd5e1;
}
QPushButton#navBtn:hover {
    background-color: #1e293b;
    color: #f8fafc;
}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #10b981;
}
QTableWidget, QListWidget, QTreeWidget {
    background-color: #0f172a;
    alternate-background-color: #162033;
    border: 1px solid #1e293b;
    border-radius: 8px;
    gridline-color: #1e293b;
    selection-background-color: #065f46;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #1e293b;
    color: #94a3b8;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #334155;
    font-weight: 600;
}
QTabWidget::pane {
    border: 1px solid #1e293b;
    border-radius: 6px;
}
QTabBar::tab {
    background-color: #1e293b;
    color: #94a3b8;
    padding: 6px 14px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background-color: #059669;
    color: #ffffff;
    font-weight: 600;
}
QCheckBox {
    spacing: 6px;
}
QProgressBar {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 5px;
    text-align: center;
    color: #f8fafc;
}
QProgressBar::chunk {
    background-color: #10b981;
    border-radius: 4px;
}
QGroupBox {
    border: 1px solid #1e293b;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
    color: #34d399;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QMenu {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 16px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #059669;
    color: #ffffff;
}
QScrollBar:vertical {
    background: #0f172a;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
"""

LIGHT_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #f8fafc;
    color: #0f172a;
    font-family: "Segoe UI", "Inter", "Vazirmatn", sans-serif;
    font-size: 13px;
}
QFrame#sidebar {
    background-color: #f1f5f9;
    border-right: 1px solid #cbd5e1;
}
QFrame#toolbarBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
}
QFrame#statusBarFrame {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
}
QPushButton {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #059669;
}
QPushButton#primaryBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#dangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#connectBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 22px;
    padding: 10px 26px;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#connectBtn[connected="true"] {
    background-color: #dc2626;
}
QPushButton#navBtn {
    text-align: left;
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 7px 10px;
    color: #334155;
}
QPushButton#navBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 8px;
}
QTableWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    selection-background-color: #d1fae5;
    selection-color: #064e3b;
}
QHeaderView::section {
    background-color: #f1f5f9;
    color: #475569;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    font-weight: 600;
}
QTabBar::tab {
    background-color: #e2e8f0;
    color: #475569;
    padding: 6px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background-color: #059669;
    color: #ffffff;
}
QGroupBox {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
    color: #047857;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_QSS if theme == "light" else DARK_QSS
