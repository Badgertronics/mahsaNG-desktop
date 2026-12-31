"""Multi-select, column-sortable Server Table Widget with icons, latency badges, and shortcut menu."""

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
from mahsa.ui.icons import get_icon

SORT_KEY_ROLE = Qt.ItemDataRole.UserRole + 1


class SortableTableItem(QTableWidgetItem):
    """QTableWidgetItem supporting typed numeric/tuple sorting via SORT_KEY_ROLE."""

    def __init__(self, text: str, sort_key=None) -> None:
        super().__init__(text)
        if sort_key is not None:
            self.setData(SORT_KEY_ROLE, sort_key)

    def __lt__(self, other: QTableWidgetItem) -> bool:
        k1 = self.data(SORT_KEY_ROLE)
        k2 = other.data(SORT_KEY_ROLE)
        if k1 is not None and k2 is not None:
            try:
                return k1 < k2
            except TypeError:
                pass
        return self.text().lower() < other.text().lower()


class ServerTableWidget(QTableWidget):
    server_selected = Signal(str)
    server_connect_requested = Signal(str)
    server_edit_requested = Signal(str)
    server_share_requested = Signal(str)
    server_duplicate_requested = Signal(list)
    server_tcping_requested = Signal(list)
    server_realping_requested = Signal(list)
    server_fragment_requested = Signal(str)
    server_delete_requested = Signal(list)
    order_changed = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(0, 5, parent)
        self.setHorizontalHeaderLabels(["Protocol", "Remarks", "Endpoint", "Transport / TLS", "Ping"])
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSortingEnabled(True)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.itemSelectionChanged.connect(self._on_selection)
        self.cellDoubleClicked.connect(self._on_double_click)

        header = self.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

    def populate(self, servers: list[ServerProfile], selected_id: str = "", active_id: str = "") -> None:
        was_sorting = self.isSortingEnabled()
        self.setSortingEnabled(False)
        self.blockSignals(True)
        self.setRowCount(len(servers))
        selected_row = -1

        for row, srv in enumerate(servers):
            proto_item = SortableTableItem(srv.protocol_enum.label, srv.protocol_enum.label.lower())
            proto_item.setData(Qt.ItemDataRole.UserRole, srv.id)
            proto_font = QFont()
            proto_font.setBold(True)
            proto_item.setFont(proto_font)
            proto_item.setForeground(QColor("#34d399"))
            ico_name = "warp" if srv.protocol == "wireguard" else ("masque" if srv.protocol == "masque" else ("chain" if srv.protocol == "chain" else "fragment"))
            proto_item.setIcon(get_icon(ico_name, "#34d399", 15))

            prefix = "● " if srv.id == active_id else ""
            rem_item = SortableTableItem(f"{prefix}{srv.remarks}", srv.remarks.lower())
            if srv.id == active_id:
                f = QFont()
                f.setBold(True)
                rem_item.setFont(f)
                rem_item.setForeground(QColor("#34d399"))

            ep_display = srv.endpoint_display()
            ep_item = SortableTableItem(ep_display, (srv.address.lower(), int(srv.port or 0)))

            tr_text = f"{srv.network or '-'}"
            if srv.tls:
                tr_text += f" / {srv.tls}"
            if srv.wnoise:
                tr_text += f" / noise:{srv.wnoise}"
            if srv.fragment_override:
                tr_text += " [frag]"
            tr_item = SortableTableItem(tr_text, tr_text.lower())

            if srv.latency_ms > 0:
                ping_text = f"{srv.latency_ms} ms"
                ping_color = QColor("#34d399") if srv.latency_ms < 300 else (QColor("#fbbf24") if srv.latency_ms < 800 else QColor("#f87171"))
                ping_sort = (0, srv.latency_ms)
            elif srv.latency_ms < 0:
                ping_text = "Timeout"
                ping_color = QColor("#f87171")
                ping_sort = (2, 999999)
            else:
                ping_text = "—"
                ping_color = QColor("#94a3b8")
                ping_sort = (1, 999999)
            ping_item = SortableTableItem(ping_text, ping_sort)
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
        self.setSortingEnabled(was_sorting)

    def server_id_at_row(self, row: int) -> str:
        if row < 0 or row >= self.rowCount():
            return ""
        item = self.item(row, 0)
        return str(item.data(Qt.ItemDataRole.UserRole) or "") if item else ""

    def current_server_id(self) -> str:
        return self.server_id_at_row(self.currentRow())

    def selected_server_ids(self) -> list[str]:
        rows = sorted({idx.row() for idx in self.selectionModel().selectedRows()}) if self.selectionModel() else []
        ids = [self.server_id_at_row(r) for r in rows]
        return [sid for sid in ids if sid]

    def visible_server_ids(self) -> list[str]:
        return [sid for r in range(self.rowCount()) if (sid := self.server_id_at_row(r))]

    def _on_selection(self) -> None:
        sid = self.current_server_id()
        if sid:
            self.server_selected.emit(sid)

    def _on_double_click(self, row: int, _col: int) -> None:
        sid = self.server_id_at_row(row)
        if sid:
            self.server_connect_requested.emit(sid)

    def _open_context_menu(self, pos) -> None:
        sids = self.selected_server_ids()
        sid = self.current_server_id() or (sids[0] if sids else "")
        if not sid:
            return
        if not sids:
            sids = [sid]
        multi = len(sids) > 1
        suffix = f" ({len(sids)})" if multi else ""

        menu = QMenu(self)
        act_conn = menu.addAction(get_icon("connect", "#34d399"), "Connect\tEnter")
        act_edit = menu.addAction(get_icon("edit", "#94a3b8"), "Edit Config\tCtrl+E")
        act_share = menu.addAction(get_icon("qr", "#94a3b8"), "Share URI / QR\tCtrl+Q")
        act_frag = menu.addAction(get_icon("fragment", "#fbbf24"), "Fragment / WARP Override")
        menu.addSeparator()
        act_tcp = menu.addAction(get_icon("ping", "#38bdf8"), f"TCP Ping{suffix}\tCtrl+P")
        act_real = menu.addAction(get_icon("speed", "#34d399"), f"Real Delay Test{suffix}\tCtrl+R")
        menu.addSeparator()
        act_dup = menu.addAction(get_icon("copy", "#94a3b8"), f"Duplicate{suffix}\tCtrl+D")
        act_del = menu.addAction(get_icon("trash", "#f87171"), f"Delete{suffix}\tDel")

        chosen = menu.exec(self.viewport().mapToGlobal(pos))
        if chosen == act_conn:
            self.server_connect_requested.emit(sid)
        elif chosen == act_edit:
            self.server_edit_requested.emit(sid)
        elif chosen == act_share:
            self.server_share_requested.emit(sid)
        elif chosen == act_frag:
            self.server_fragment_requested.emit(sid)
        elif chosen == act_tcp:
            self.server_tcping_requested.emit(sids)
        elif chosen == act_real:
            self.server_realping_requested.emit(sids)
        elif chosen == act_dup:
            self.server_duplicate_requested.emit(sids)
        elif chosen == act_del:
            self.server_delete_requested.emit(sids)
