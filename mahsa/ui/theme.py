"""Modern Obsidian Dark & Clean Light Qt6 QSS themes with ultra-slim pill scrollbars & crisp tooltips."""

from __future__ import annotations

DARK_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #090d16;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", "Vazirmatn", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QLabel, QCheckBox, QRadioButton {
    background-color: transparent;
}
QLabel#speedPill {
    background-color: #151e30;
    border: 1px solid #233047;
    border-radius: 12px;
    padding: 4px 12px;
    color: #94a3b8;
    font-weight: 600;
}
QPushButton#statusBtn {
    background: transparent;
    border: none;
    text-align: left;
    padding: 4px 6px;
    color: #cbd5e1;
}
QPushButton#statusBtn:hover {
    color: #34d399;
    background: transparent;
}
QFrame#sidebar {
    background-color: #0d1321;
    border-right: 1px solid #1b2437;
}
QFrame#toolbarBar {
    background-color: #0d1321;
    border-bottom: 1px solid #1b2437;
}
QFrame#statusBarFrame {
    background-color: #0d1321;
    border-top: 1px solid #1b2437;
}
QFrame#updateBanner {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #065f46, stop:1 #0e7490);
    border-bottom: 1px solid #10b981;
}
QLabel#sectionHeader {
    color: #64748b;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.8px;
    padding: 8px 6px 2px 6px;
    background: transparent;
}
QLabel#helpBadge {
    background-color: #162032;
    color: #94a3b8;
    border: 1px solid #28354d;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#helpBadge:hover {
    background-color: #064e3b;
    color: #6ee7b7;
    border-color: #10b981;
}
QToolTip {
    background-color: #131c2e;
    color: #f1f5f9;
    border: 1px solid #10b981;
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 12px;
}
QPushButton {
    background-color: #151e30;
    color: #e2e8f0;
    border: 1px solid #233047;
    border-radius: 8px;
    padding: 6px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #1d2940;
    border-color: #10b981;
}
QPushButton:pressed {
    background-color: #065f46;
}
QPushButton:disabled {
    color: #475569;
    background-color: #111827;
    border-color: #1b2437;
}
QPushButton#primaryBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#addIconBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#addIconBtn:hover {
    background-color: #10b981;
}
QPushButton#iconBtn {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#iconBtn:hover {
    background-color: #f1f5f9;
    border-color: #059669;
}
QPushButton#addIconBtn::menu-indicator, QPushButton#iconBtn::menu-indicator {
    image: none;
    width: 0px;
    height: 0px;
}
QPushButton#primaryBtn:hover {
    background-color: #10b981;
}
QPushButton#addIconBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#addIconBtn:hover {
    background-color: #10b981;
}
QPushButton#iconBtn {
    background-color: #151e30;
    color: #e2e8f0;
    border: 1px solid #233047;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#iconBtn:hover {
    background-color: #1d2940;
    border-color: #10b981;
}
QPushButton#addIconBtn::menu-indicator, QPushButton#iconBtn::menu-indicator {
    image: none;
    width: 0px;
    height: 0px;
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
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:1 #06b6d4);
    color: #042f2e;
    border: none;
    border-radius: 20px;
    padding: 9px 24px;
    font-size: 13.5px;
    font-weight: 700;
}
QPushButton#connectBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #34d399, stop:1 #22d3ee);
}
QPushButton#connectBtn[connected="true"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ef4444, stop:1 #e11d48);
    color: #ffffff;
}
QPushButton#connectBtn[connected="true"]:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #f87171, stop:1 #fb7185);
}
QPushButton#navBtn {
    text-align: left;
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 7px 10px;
    color: #cbd5e1;
    font-size: 12.5px;
}
QPushButton#navBtn:hover {
    background-color: #172033;
    color: #ffffff;
}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #131c2e;
    color: #f8fafc;
    border: 1px solid #233047;
    border-radius: 8px;
    padding: 6px 10px;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #10b981;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #131c2e;
    color: #f8fafc;
    border: 1px solid #26354d;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #059669;
    selection-color: #ffffff;
    outline: 0;
}
QComboBox QAbstractItemView::item {
    padding: 6px 10px;
    border-radius: 5px;
    color: #f8fafc;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: #059669;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: #233047;
    margin: 4px 8px;
}
QTableView, QTableWidget, QListWidget, QTreeWidget {
    background-color: #0b1120;
    alternate-background-color: #0f172a;
    border: 1px solid #1b2437;
    border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: #065f46;
    selection-color: #ffffff;
    outline: 0;
}
QTableView::item, QListWidget::item {
    padding: 4px 8px;
    border: none;
}
QTableView::item:hover {
    background-color: rgba(255, 255, 255, 0.04);
}
QHeaderView::section {
    background-color: #111827;
    color: #94a3b8;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #1e293b;
    font-weight: 600;
    font-size: 12px;
}
QHeaderView::section:hover {
    color: #f8fafc;
    background-color: #162032;
}
QTabWidget::pane {
    border: 1px solid #1b2437;
    border-radius: 8px;
}
QTabBar::tab {
    background-color: transparent;
    color: #94a3b8;
    padding: 7px 14px;
    margin: 2px 2px 0 2px;
    border-radius: 7px;
    font-weight: 500;
}
QTabBar::tab:hover {
    background-color: #162032;
    color: #e2e8f0;
}
QTabBar::tab:selected {
    background-color: #065f46;
    color: #ecfdf5;
    font-weight: 600;
}
QProgressBar {
    background-color: #131c2e;
    border: 1px solid #233047;
    border-radius: 6px;
    text-align: center;
    color: #f8fafc;
    min-height: 16px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:1 #06b6d4);
    border-radius: 5px;
}
QGroupBox {
    border: 1px solid #1b2437;
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 10px;
    font-weight: 600;
    color: #34d399;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QMenu {
    background-color: #131c2e;
    border: 1px solid #26354d;
    border-radius: 8px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 18px;
    border-radius: 5px;
}
QMenu::item:selected {
    background-color: #059669;
    color: #ffffff;
}
/* Modern ultra-slim arrowless pill scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 2px 1px 2px 1px;
}
QScrollBar::handle:vertical {
    background: rgba(148, 163, 184, 0.28);
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(52, 211, 153, 0.65);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
    width: 0px;
    background: none;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QScrollBar:horizontal {
    background: transparent;
    height: 7px;
    margin: 1px 2px 1px 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(148, 163, 184, 0.28);
    border-radius: 3px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: rgba(52, 211, 153, 0.65);
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
    height: 0px;
    background: none;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
"""

LIGHT_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #f8fafc;
    color: #0f172a;
    font-family: "Segoe UI", "Inter", "Vazirmatn", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QLabel, QCheckBox, QRadioButton {
    background-color: transparent;
}
QLabel#speedPill {
    background-color: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 12px;
    padding: 4px 12px;
    color: #475569;
    font-weight: 600;
}
QPushButton#statusBtn {
    background: transparent;
    border: none;
    text-align: left;
    padding: 4px 6px;
    color: #334155;
}
QPushButton#statusBtn:hover {
    color: #059669;
    background: transparent;
}
QFrame#sidebar {
    background-color: #f1f5f9;
    border-right: 1px solid #e2e8f0;
}
QFrame#toolbarBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
}
QFrame#statusBarFrame {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
}
QFrame#updateBanner {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #0891b2);
    border-bottom: 1px solid #047857;
}
QLabel#sectionHeader {
    color: #64748b;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.8px;
    padding: 8px 6px 2px 6px;
    background: transparent;
}
QLabel#helpBadge {
    background-color: #e2e8f0;
    color: #475569;
    border: 1px solid #cbd5e1;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#helpBadge:hover {
    background-color: #d1fae5;
    color: #047857;
    border-color: #10b981;
}
QToolTip {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #10b981;
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 12px;
}
QPushButton {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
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
QPushButton#addIconBtn {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#addIconBtn:hover {
    background-color: #10b981;
}
QPushButton#iconBtn {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#iconBtn:hover {
    background-color: #f1f5f9;
    border-color: #059669;
}
QPushButton#addIconBtn::menu-indicator, QPushButton#iconBtn::menu-indicator {
    image: none;
    width: 0px;
    height: 0px;
}
QPushButton#dangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
    font-weight: 600;
}
QPushButton#connectBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #0891b2);
    color: #ffffff;
    border: none;
    border-radius: 20px;
    padding: 9px 24px;
    font-size: 13.5px;
    font-weight: 700;
}
QPushButton#connectBtn[connected="true"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #dc2626, stop:1 #e11d48);
}
QPushButton#navBtn {
    text-align: left;
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 7px 10px;
    color: #334155;
    font-size: 12.5px;
}
QPushButton#navBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 10px;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #059669;
    selection-color: #ffffff;
    outline: 0;
}
QComboBox QAbstractItemView::item {
    padding: 6px 10px;
    border-radius: 5px;
    color: #0f172a;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: #059669;
    color: #ffffff;
}
QTableView, QTableWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: #d1fae5;
    selection-color: #064e3b;
    outline: 0;
}
QHeaderView::section {
    background-color: #f1f5f9;
    color: #475569;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    font-weight: 600;
}
QTabBar::tab {
    background-color: transparent;
    color: #475569;
    padding: 7px 14px;
    border-radius: 7px;
}
QTabBar::tab:selected {
    background-color: #059669;
    color: #ffffff;
    font-weight: 600;
}
QGroupBox {
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 10px;
    font-weight: 600;
    color: #047857;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 2px 1px 2px 1px;
}
QScrollBar::handle:vertical {
    background: rgba(100, 116, 139, 0.35);
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(5, 150, 105, 0.7);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    height: 0px;
    width: 0px;
    background: none;
}
QScrollBar:horizontal {
    background: transparent;
    height: 7px;
    margin: 1px 2px 1px 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(100, 116, 139, 0.35);
    border-radius: 3px;
    min-width: 28px;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_QSS if theme == "light" else DARK_QSS
