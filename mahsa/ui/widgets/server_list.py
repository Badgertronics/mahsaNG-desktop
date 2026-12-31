"""Server list table widget with latency badges, protocol tags, drag-reorder, and context menu."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMenu,
    QTableWidget,
    QTableWidgetItem,
)

from mahsa.models import ServerProfile


class ServerTableWidget(QTableWidget):
    server_selected = Signal(str)
    server_connect_requested = Signal(str)
    server_edit_requested = Signal(str)
    server_share_requested = Signal(str)
    server_duplicate_requested = Signal(str)
    server_tcping_requested = Signal(str)
    server_realping_requested = Signal(str)
    server_fragment_requested = Signal(str)
    server_delete_requested = Signal(str)
    order_changed = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(0, 5, parent)
        self.setHorizontalHeaderLabels(["Protocol", "Remarks", "Endpoint", "Transport / TLS", "Ping"])
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.itemSelectionChanged.connect(self._on_selection)
        self.cellDoubleClicked.connect(self._on_double_click)

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self._row_ids: list[str] = []

    def populate(self, servers: list[ServerProfile], selected_id: str = "", active_id: str = "") -> None:
        self.blockSignals(True)
        self.setRowCount(len(servers))
        self._row_ids = [s.id for s in servers]
        selected_row = -1

        for row, srv in enumerate(servers):
            proto_item = QTableWidgetItem(srv.protocol_enum.label)
            proto_item.setData(Qt.ItemDataRole.UserRole, srv.id)
            proto_font = QFont()
            proto_font.setBold(True)
            proto_item.setFont(proto_font)
            proto_item.setForeground(QColor("#34d399"))

            prefix = "● " if srv.id == active_id else ""
            rem_item = QTableWidgetItem(f"{prefix}{srv.remarks}")
            if srv.id == active_id:
                f = QFont()
                f.setBold(True)
                rem_item.setFont(f)
                rem_item.setForeground(QColor("#34d399"))

            ep_item = QTableWidgetItem(srv.endpoint_display())
            tr_text = f"{srv.network or '-'}"
            if srv.tls:
                tr_text += f" / {srv.tls}"
            if srv.wnoise:
                tr_text += f" / noise:{srv.wnoise}"
            if srv.fragment_override:
                tr_text += " [frag]"
            tr_item = QTableWidgetItem(tr_text)

            if srv.latency_ms > 0:
                ping_text = f"{srv.latency_ms} ms"
                ping_color = QColor("#34d399") if srv.latency_ms < 300 else (QColor("#fbbf24") if srv.latency_ms < 800 else QColor("#f87171"))
            elif srv.latency_ms < 0:
                ping_text = "Timeout"
                ping_color = QColor("#f87171")
            else:
                ping_text = "—"
                ping_color = QColor("#94a3b8")
            ping_item = QTableWidgetItem(ping_text)
            ping_item.setForeground(ping_color)
            ping_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.setItem(row, 0, proto_item)
            self.setItem(row, 1, rem_item)
            self.setItem(row, 2, ep_item)
            self.setItem(row, 3, tr_item)
            self.setItem(row, 4, ping_item)

            if srv.id == selected_id:
                selected_row = row

        if selected_row >= 0:
            self.selectRow(selected_row)
        self.blockSignals(False)

    def current_server_id(self) -> str:
        row = self.currentRow()
        if 0 <= row < len(self._row_ids):
            return self._row_ids[row]
        return ""

    def _on_selection(self) -> None:
        sid = self.current_server_id()
        if sid:
            self.server_selected.emit(sid)

    def _on_double_click(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._row_ids):
            self.server_connect_requested.emit(self._row_ids[row])

    def _open_context_menu(self, pos) -> None:
        sid = self.current_server_id()
        if not sid:
            return
        menu = QMenu(self)
        act_conn = menu.addAction("Connect")
        act_edit = menu.addAction("Edit Config")
        act_share = menu.addAction("Share URI / QR Code")
        act_frag = menu.addAction("Fragment / WARP Override")
        menu.addSeparator()
        act_tcp = menu.addAction("TCP Ping")
        act_real = menu.addAction("Real Delay Test")
        menu.addSeparator()
        act_dup = menu.addAction("Duplicate")
        act_up = menu.addAction("Move Up")
        act_down = menu.addAction("Move Down")
        menu.addSeparator()
        act_del = menu.addAction("Delete")

        chosen = menu.exec(self.viewport().mapToGlobal(pos))
        row = self.currentRow()
        if chosen == act_conn:
            self.server_connect_requested.emit(sid)
        elif chosen == act_edit:
            self.server_edit_requested.emit(sid)
        elif chosen == act_share:
            self.server_share_requested.emit(sid)
        elif chosen == act_frag:
            self.server_fragment_requested.emit(sid)
        elif chosen == act_tcp:
            self.server_tcping_requested.emit(sid)
        elif chosen == act_real:
            self.server_realping_requested.emit(sid)
        elif chosen == act_dup:
            self.server_duplicate_requested.emit(sid)
        elif chosen == act_up and row > 0:
            self.order_changed.emit(row, row - 1)
        elif chosen == act_down and row < len(self._row_ids) - 1:
            self.order_changed.emit(row, row + 1)
        elif chosen == act_del:
            self.server_delete_requested.emit(sid)
