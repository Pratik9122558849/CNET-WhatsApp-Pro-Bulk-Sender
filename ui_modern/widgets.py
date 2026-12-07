import os
from typing import Any, Dict, List, Optional, Set
from PyQt5.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSortFilterProxyModel, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ui_modern.theme import THEMES


class StatCard(QFrame):
    """Modern KPI metric card replacing legacy LCD counters."""

    def __init__(self, title: str, subtitle: str = "", accent_color: str = "#10B981", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("card", True)
        self._accent_color = accent_color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self._dot = QFrame()
        self._dot.setFixedSize(9, 9)
        self._dot.setStyleSheet(f"background-color: {accent_color}; border-radius: 4px; border: none;")

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("MutedLabel")
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")

        top_row.addWidget(self._dot)
        top_row.addWidget(self.title_lbl)
        top_row.addStretch()

        self.value_lbl = QLabel("0")
        self.value_lbl.setStyleSheet("font-size: 26px; font-weight: 800;")

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("MutedLabel")
        self.sub_lbl.setStyleSheet("font-size: 11px;")

        layout.addLayout(top_row)
        layout.addWidget(self.value_lbl)
        layout.addWidget(self.sub_lbl)

    def set_value(self, value: int, subtitle: str = None):
        self.value_lbl.setText(f"{value:,}")
        if subtitle is not None:
            self.sub_lbl.setText(subtitle)

    def set_labels(self, title: str, subtitle: str):
        self.title_lbl.setText(title)
        self.sub_lbl.setText(subtitle)


class DonutProgressChart(QWidget):
    """Custom QPainter donut chart displaying real-time success/failed/pending ratio."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(130, 130)
        self.setMaximumSize(150, 150)
        self._total = 0
        self._success = 0
        self._failed = 0
        self._theme = "dark"

    def set_theme(self, theme_name: str):
        self._theme = theme_name
        self.update()

    def set_counts(self, total: int, success: int, failed: int):
        self._total = max(0, total)
        self._success = max(0, success)
        self._failed = max(0, failed)
        self.update()

    def paintEvent(self, event):
        t = THEMES.get(self._theme, THEMES["dark"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        side = min(self.width(), self.height())
        margin = 12
        rect = QRectF(
            (self.width() - side) / 2 + margin,
            (self.height() - side) / 2 + margin,
            side - 2 * margin,
            side - 2 * margin,
        )

        stroke = 11
        # Track background
        track_pen = QPen(QColor(t["border_strong"]), stroke, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        if self._total > 0:
            processed = min(self._total, self._success + self._failed)
            success_span = int(round((self._success / self._total) * 360 * 16))
            failed_span = int(round((self._failed / self._total) * 360 * 16))

            start_angle = 90 * 16
            if success_span > 0:
                pen_ok = QPen(QColor(t["accent"]), stroke, Qt.SolidLine, Qt.FlatCap)
                painter.setPen(pen_ok)
                painter.drawArc(rect, start_angle, -success_span)
                start_angle -= success_span

            if failed_span > 0:
                pen_fail = QPen(QColor(t["danger"]), stroke, Qt.SolidLine, Qt.FlatCap)
                painter.setPen(pen_fail)
                painter.drawArc(rect, start_angle, -failed_span)

            pct = int(round((processed / self._total) * 100))
        else:
            pct = 0

        # Center percentage text
        painter.setPen(QColor(t["text_primary"]))
        font_pct = QFont()
        font_pct.setPointSize(16)
        font_pct.setBold(True)
        painter.setFont(font_pct)
        painter.drawText(rect, Qt.AlignCenter, f"{pct}%")


class StatusPill(QLabel):
    """Semantic status pill badge."""

    STYLES = {
        "idle": ("#64748B", "rgba(100, 116, 139, 0.16)"),
        "initializing": ("#3B82F6", "rgba(59, 130, 246, 0.16)"),
        "waiting_login": ("#F59E0B", "rgba(245, 158, 11, 0.18)"),
        "running": ("#10B981", "rgba(16, 185, 129, 0.18)"),
        "paused": ("#F59E0B", "rgba(245, 158, 11, 0.18)"),
        "completed": ("#10B981", "rgba(16, 185, 129, 0.20)"),
        "stopped": ("#EF4444", "rgba(239, 68, 68, 0.16)"),
    }

    def __init__(self, text: str = "Idle", state: str = "idle", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.set_state(state, text)

    def set_state(self, state: str, text: str):
        fg, bg = self.STYLES.get(state, self.STYLES["idle"])
        self.setText(f"●  {text}")
        self.setStyleSheet(
            f"color: {fg}; background-color: {bg}; border: 1px solid {fg}; "
            f"border-radius: 12px; padding: 4px 12px; font-size: 12px; font-weight: 700;"
        )


class ContactsTableModel(QAbstractTableModel):
    """In-memory high-performance table model synced with persistent ContactsStore."""

    selection_toggled = pyqtSignal(int, bool)

    def __init__(self, headers=None, parent=None):
        super().__init__(parent)
        self._headers = headers or ["Select", "Phone Number", "Name", "Batch", "WhatsApp", "Status"]
        self._rows: List[Dict[str, Any]] = []
        self._indices_by_num: Dict[str, List[int]] = {}
        self._theme = "dark"
        self._wa_labels = {
            "available": "✓  Available",
            "not_available": "✕  Not on WA",
            "unknown": "•  Unknown",
        }

    def set_theme(self, theme_name: str):
        self._theme = theme_name
        if self._rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._rows) - 1, 5))

    def set_headers(self, headers: List[str]):
        self._headers = headers
        self.headerDataChanged.emit(Qt.Horizontal, 0, len(self._headers) - 1)

    def set_wa_labels(self, available_txt: str, not_available_txt: str, unknown_txt: str):
        self._wa_labels = {
            "available": f"✓  {available_txt}",
            "not_available": f"✕  {not_available_txt}",
            "unknown": f"•  {unknown_txt}",
        }
        if self._rows:
            self.dataChanged.emit(self.index(0, 4), self.index(len(self._rows) - 1, 4))

    def _rebuild_index(self):
        self._indices_by_num = {}
        for idx, row in enumerate(self._rows):
            self._indices_by_num.setdefault(str(row["num"]), []).append(idx)

    def load_contacts(self, rows: List[Dict[str, Any]]):
        self.beginResetModel()
        self._rows = []
        for r in rows:
            self._rows.append(
                {
                    "id": int(r.get("id", 0)),
                    "batch_id": int(r.get("batch_id", 0)),
                    "batch_name": str(r.get("batch_name", "") or ""),
                    "num": str(r.get("num", "")),
                    "name": str(r.get("name", "") or ""),
                    "wa_status": str(r.get("wa_status", "unknown") or "unknown"),
                    "status": str(r.get("status", "Pending") or "Pending"),
                    "res": str(r.get("res", "pending") or "pending"),
                    "selected": bool(r.get("selected", True)),
                }
            )
        self._rebuild_index()
        self.endResetModel()

    def load_numbers(self, numbers: List[str]):
        rows = [
            {
                "id": idx + 1,
                "batch_id": 0,
                "batch_name": "",
                "num": str(n),
                "name": "",
                "wa_status": "unknown",
                "status": "Pending",
                "res": "pending",
                "selected": True,
            }
            for idx, n in enumerate(numbers)
        ]
        self.load_contacts(rows)

    def clear(self):
        self.beginResetModel()
        self._rows = []
        self._indices_by_num = {}
        self.endResetModel()

    def update_contact(self, num: str, status_label: str, res_state: str):
        indices = self._indices_by_num.get(str(num), [])
        for idx in indices:
            self._rows[idx]["status"] = status_label
            self._rows[idx]["res"] = res_state
            self.dataChanged.emit(self.index(idx, 0), self.index(idx, 5))

    def update_contact_info(self, num: str, wa_status: str, fetched_name: str = ""):
        indices = self._indices_by_num.get(str(num), [])
        clean_name = (fetched_name or "").strip()
        for idx in indices:
            row = self._rows[idx]
            row["wa_status"] = wa_status
            if wa_status == "not_available":
                row["selected"] = False
            if clean_name and not (row.get("name") or "").strip():
                row["name"] = clean_name
            self.dataChanged.emit(self.index(idx, 0), self.index(idx, 5))

    def set_rows_selected(self, row_indices: List[int], selected: bool) -> List[int]:
        updated_ids: List[int] = []
        for idx in row_indices:
            if 0 <= idx < len(self._rows):
                self._rows[idx]["selected"] = bool(selected)
                cid = int(self._rows[idx].get("id", 0))
                if cid:
                    updated_ids.append(cid)
                self.dataChanged.emit(self.index(idx, 0), self.index(idx, 0))
        return updated_ids

    def row_at(self, row: int) -> Dict[str, Any]:
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return {}

    def row_state(self, row: int) -> str:
        if 0 <= row < len(self._rows):
            return self._rows[row]["res"]
        return "pending"

    def get_numbers_by_state(self, state: str) -> List[str]:
        if state == "all":
            return [r["num"] for r in self._rows]
        return [r["num"] for r in self._rows if r["res"] == state]

    def get_selected_contacts(
        self,
        allowed_source_rows: Optional[Set[int]] = None,
        batch_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        seen = set()
        selected: List[Dict[str, Any]] = []
        for idx, r in enumerate(self._rows):
            if allowed_source_rows is not None and idx not in allowed_source_rows:
                continue
            if batch_id is not None and int(batch_id) > 0 and int(r.get("batch_id", 0)) != int(batch_id):
                continue
            if not r.get("selected"):
                continue
            num = str(r.get("num", ""))
            if num and num not in seen:
                seen.add(num)
                selected.append(r)
        return selected

    def get_all_rows(self) -> List[Dict[str, Any]]:
        return list(self._rows)

    def counts(self):
        total = len(self._rows)
        success = sum(1 for r in self._rows if r["res"] == "success")
        failed = sum(1 for r in self._rows if r["res"] == "failed")
        pending = total - success - failed
        return total, success, failed, pending

    def extended_counts(self):
        total = len(self._rows)
        success = sum(1 for r in self._rows if r["res"] == "success")
        failed = sum(1 for r in self._rows if r["res"] == "failed")
        pending = total - success - failed
        available = sum(1 for r in self._rows if r.get("wa_status") == "available")
        not_available = sum(1 for r in self._rows if r.get("wa_status") == "not_available")
        selected = sum(1 for r in self._rows if r.get("selected"))
        return total, success, failed, pending, available, not_available, selected

    def rowCount(self, parent=QModelIndex()):
        return len(self._rows)

    def columnCount(self, parent=QModelIndex()):
        return 6

    def flags(self, index: QModelIndex):
        if not index.isValid():
            return Qt.NoItemFlags
        base = super().flags(index)
        if index.column() == 0:
            return base | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled
        return base

    def setData(self, index: QModelIndex, value, role=Qt.EditRole):
        if not index.isValid():
            return False
        if index.column() == 0 and role == Qt.CheckStateRole:
            checked = value == Qt.Checked
            row = self._rows[index.row()]
            row["selected"] = checked
            self.dataChanged.emit(index, index)
            cid = int(row.get("id", 0))
            if cid:
                self.selection_toggled.emit(cid, checked)
            return True
        return False

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            if 0 <= section < len(self._headers):
                return self._headers[section]
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        col = index.column()
        t = THEMES.get(self._theme, THEMES["dark"])

        if col == 0 and role == Qt.CheckStateRole:
            return Qt.Checked if row.get("selected") else Qt.Unchecked

        if role == Qt.DisplayRole:
            if col == 0:
                return ""
            if col == 1:
                return row["num"]
            if col == 2:
                return row.get("name") or "—"
            if col == 3:
                return row.get("batch_name") or "—"
            if col == 4:
                wa = row.get("wa_status", "unknown")
                return self._wa_labels.get(wa, self._wa_labels["unknown"])
            if col == 5:
                st = row.get("status", "Pending")
                if row["res"] == "success":
                    return f"✓  {st}"
                if row["res"] == "failed":
                    return f"✕  {st}"
                return f"•  {st}"

        if role == Qt.ToolTipRole:
            if col in (2, 3):
                return f"{row.get('name') or 'No Name'} ({row.get('batch_name') or 'No Batch'})"

        if role == Qt.ForegroundRole:
            if col == 4:
                wa = row.get("wa_status", "unknown")
                if wa == "available":
                    return QColor(t["accent_text"])
                if wa == "not_available":
                    return QColor(t["danger"])
                return QColor(t["text_muted"])
            if col == 5:
                if row["res"] == "success":
                    return QColor(t["accent_text"])
                if row["res"] == "failed":
                    return QColor(t["danger"])
                return QColor(t["text_muted"])
            if col in (2, 3):
                return QColor(t["text_secondary"])
            return QColor(t["text_primary"])

        if role == Qt.TextAlignmentRole:
            if col in (0, 4, 5):
                return int(Qt.AlignCenter)
            return int(Qt.AlignLeft | Qt.AlignVCenter)

        return None


class ContactsFilterProxyModel(QSortFilterProxyModel):
    """Filter contacts table by batch, search query, WA availability, selection, or result state."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status_filter = "all"
        self._batch_id = 0
        self._search_text = ""

    def set_status_filter(self, status: str):
        self._status_filter = status
        self.invalidateFilter()

    def set_batch_filter(self, batch_id: int):
        self._batch_id = int(batch_id or 0)
        self.invalidateFilter()

    def set_search_text(self, text: str):
        self._search_text = text.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model: ContactsTableModel = self.sourceModel()
        if model is None:
            return True
        row = model.row_at(source_row)
        if not row:
            return False
        if self._batch_id > 0 and int(row.get("batch_id", 0)) != self._batch_id:
            return False
        if self._status_filter == "selected":
            if not row.get("selected"):
                return False
        elif self._status_filter == "available":
            if row.get("wa_status") != "available":
                return False
        elif self._status_filter == "not_available":
            if row.get("wa_status") != "not_available":
                return False
        elif self._status_filter != "all":
            if row.get("res") != self._status_filter:
                return False
        if self._search_text:
            hay = " ".join(
                [
                    str(row.get("num", "")),
                    str(row.get("name", "")),
                    str(row.get("batch_name", "")),
                    str(row.get("wa_status", "")),
                    str(row.get("status", "")),
                ]
            ).lower()
            if self._search_text not in hay:
                return False
        return True


class CampaignMessagesTableModel(QAbstractTableModel):
    """Table model displaying persisted campaign message logs (time, number, message, image, status)."""

    STATUS_LABELS = {
        "double_tick": "✓✓  Double Tick",
        "single_tick": "✓  Single Tick",
        "sent": "●  Sent",
        "error": "✕  Error",
    }

    def __init__(self, headers=None, parent=None):
        super().__init__(parent)
        self._headers = headers or ["Time", "Number", "Message", "Image", "Status"]
        self._rows: List[Dict[str, Any]] = []
        self._theme = "dark"

    def set_theme(self, theme_name: str):
        self._theme = theme_name
        if self._rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._rows) - 1, 4))

    def set_headers(self, headers: List[str]):
        self._headers = headers
        self.headerDataChanged.emit(Qt.Horizontal, 0, 4)

    def set_messages(self, rows: List[Dict[str, Any]]):
        self.beginResetModel()
        self._rows = [dict(r) for r in rows]
        self.endResetModel()

    def prepend_message(self, row: Dict[str, Any]):
        self.beginInsertRows(QModelIndex(), 0, 0)
        self._rows.insert(0, dict(row))
        self.endInsertRows()

    def clear(self):
        self.beginResetModel()
        self._rows = []
        self.endResetModel()

    def get_row(self, row_idx: int) -> Dict[str, Any]:
        if 0 <= row_idx < len(self._rows):
            return self._rows[row_idx]
        return {}

    def get_all_rows(self) -> List[Dict[str, Any]]:
        return list(self._rows)

    def counts(self):
        total = len(self._rows)
        double_tick = sum(1 for r in self._rows if r.get("status") == "double_tick")
        single_tick = sum(1 for r in self._rows if r.get("status") == "single_tick")
        sent = sum(1 for r in self._rows if r.get("status") == "sent")
        error = sum(1 for r in self._rows if r.get("status") == "error")
        return total, double_tick, single_tick, sent, error

    def rowCount(self, parent=QModelIndex()):
        return len(self._rows)

    def columnCount(self, parent=QModelIndex()):
        return 5

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            if 0 <= section < len(self._headers):
                return self._headers[section]
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        col = index.column()
        t = THEMES.get(self._theme, THEMES["dark"])

        if role == Qt.DisplayRole:
            if col == 0:
                return row.get("sent_at", "")
            if col == 1:
                return row.get("number", "")
            if col == 2:
                msg = (row.get("message_text") or "").replace("\n", " ").strip()
                if not msg:
                    return "—"
                return (msg[:56] + "…") if len(msg) > 56 else msg
            if col == 3:
                img = (row.get("image_path") or "").strip()
                return f"🖼 {os.path.basename(img)}" if img else "—"
            if col == 4:
                st = row.get("status", "sent")
                return self.STATUS_LABELS.get(st, st)

        if role == Qt.ToolTipRole:
            if col == 2:
                return row.get("message_text") or ""
            if col == 3:
                return row.get("image_path") or ""
            if col == 4:
                return row.get("detail") or row.get("status", "")

        if role == Qt.ForegroundRole:
            if col == 4:
                st = row.get("status", "sent")
                if st == "double_tick":
                    return QColor(t["accent_text"])
                if st in ("single_tick", "sent"):
                    return QColor(t["info"])
                if st == "error":
                    return QColor(t["danger"])
                return QColor(t["text_muted"])
            if col in (0, 3):
                return QColor(t["text_secondary"])
            return QColor(t["text_primary"])

        if role == Qt.TextAlignmentRole:
            if col in (0, 3, 4):
                return int(Qt.AlignCenter)
            return int(Qt.AlignLeft | Qt.AlignVCenter)

        return None


class CampaignMessagesFilterProxyModel(QSortFilterProxyModel):
    """Filter campaign message logs by delivery status ('all', 'double_tick', 'single_tick', 'sent', 'error') and text."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status_filter = "all"
        self._search_text = ""

    def set_status_filter(self, status: str):
        self._status_filter = status
        self.invalidateFilter()

    def set_search_text(self, text: str):
        self._search_text = text.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model: CampaignMessagesTableModel = self.sourceModel()
        if model is None:
            return True
        row = model.get_row(source_row)
        if self._status_filter != "all":
            if row.get("status") != self._status_filter:
                return False
        if self._search_text:
            hay = " ".join(
                [
                    str(row.get("sent_at", "")),
                    str(row.get("number", "")),
                    str(row.get("message_text", "")),
                    str(row.get("image_path", "")),
                    str(row.get("detail", "")),
                ]
            ).lower()
            if self._search_text not in hay:
                return False
        return True

