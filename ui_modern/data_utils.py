import csv
import os
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import xlrd


def normalize_phone(raw_val: str, area_code: str = "") -> str:
    """Normalize a raw phone string and apply area_code prefix if needed."""
    cleaned = re.sub(r"[^\d]", "", str(raw_val).strip())
    if len(cleaned) < 9:
        return ""
    area = re.sub(r"[^\d]", "", str(area_code).strip())
    if area:
        if cleaned.startswith(area):
            pass
        elif cleaned.startswith("0"):
            cleaned = area + cleaned[1:]
        else:
            cleaned = area + cleaned
    return cleaned


_HEADER_KEYWORDS = {
    "name",
    "full name",
    "fullname",
    "guest",
    "guest name",
    "customer",
    "customer name",
    "client",
    "contact",
    "contact name",
    "first name",
    "phone",
    "phone number",
    "mobile",
    "mobile number",
    "number",
    "whatsapp",
    "whatsapp number",
    "tel",
    "telephone",
    "sr",
    "sr no",
    "s.no",
    "sno",
    "sl",
    "sl no",
    "id",
}


def _col_ref_to_index(cell_ref: str) -> Optional[int]:
    match = re.match(r"^([A-Za-z]+)", str(cell_ref or "").strip())
    if not match:
        return None
    col_str = match.group(1).upper()
    idx = 0
    for ch in col_str:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _read_xlsx_stdlib(path: str) -> List[List[str]]:
    """Lightweight .xlsx reader preserving 2D rows via Python stdlib zipfile + XML parsing."""
    rows: List[List[str]] = []
    with zipfile.ZipFile(path, "r") as zf:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}si"):
                    texts = [t.text or "" for t in si.iter() if t.tag.endswith("}t")]
                    shared_strings.append("".join(texts))

        sheet_names = sorted(
            n for n in zf.namelist()
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        if not sheet_names:
            return rows

        sheet_root = ET.fromstring(zf.read(sheet_names[0]))
        for row_elem in sheet_root.iter():
            if not row_elem.tag.endswith("}row"):
                continue
            row_cells: Dict[int, str] = {}
            seq_idx = 0
            for cell in row_elem:
                if not cell.tag.endswith("}c"):
                    continue
                col_idx = _col_ref_to_index(cell.attrib.get("r", ""))
                if col_idx is None:
                    col_idx = seq_idx
                seq_idx = max(seq_idx + 1, col_idx + 1)

                cell_type = cell.attrib.get("t", "")
                val_elem = None
                inline_elem = None
                for child in cell:
                    if child.tag.endswith("}v"):
                        val_elem = child
                    elif child.tag.endswith("}is"):
                        inline_elem = child

                text = ""
                if cell_type == "s" and val_elem is not None and val_elem.text is not None:
                    idx = int(val_elem.text)
                    if 0 <= idx < len(shared_strings):
                        text = shared_strings[idx]
                elif cell_type == "inlineStr" and inline_elem is not None:
                    texts = [t.text or "" for t in inline_elem.iter() if t.tag.endswith("}t")]
                    text = "".join(texts)
                elif val_elem is not None and val_elem.text is not None:
                    text = val_elem.text.strip()
                    if text.endswith(".0"):
                        text = text[:-2]
                row_cells[col_idx] = text.strip()

            if row_cells:
                max_col = max(row_cells.keys())
                row_vals = [row_cells.get(c, "") for c in range(max_col + 1)]
                if any(v for v in row_vals):
                    rows.append(row_vals)
    return rows


def _iter_rows_from_file(path: str) -> List[List[str]]:
    ext = os.path.splitext(path)[1].lower()
    rows: List[List[str]] = []

    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.reader(f)
            for row in reader:
                cleaned = [str(c or "").strip() for c in row]
                if any(cleaned):
                    rows.append(cleaned)
    elif ext == ".xls":
        wb = xlrd.open_workbook(path)
        sheet = wb.sheet_by_index(0)
        for r in range(sheet.nrows):
            row_vals: List[str] = []
            for c in range(sheet.ncols):
                val = sheet.cell_value(r, c)
                if isinstance(val, float):
                    if val.is_integer():
                        val = str(int(val))
                    else:
                        val = str(val)
                row_vals.append(str(val or "").strip())
            if any(row_vals):
                rows.append(row_vals)
    elif ext == ".xlsx":
        try:
            import openpyxl
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            ws = wb.active
            for row in ws.iter_rows(values_only=True):
                row_vals = []
                for val in row:
                    if val is None:
                        row_vals.append("")
                    elif isinstance(val, float) and val.is_integer():
                        row_vals.append(str(int(val)))
                    else:
                        row_vals.append(str(val).strip())
                if any(row_vals):
                    rows.append(row_vals)
        except ImportError:
            rows = _read_xlsx_stdlib(path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    return rows


def _clean_candidate_name(raw_val: str) -> str:
    txt = re.sub(r"\s+", " ", str(raw_val or "").strip())
    if not txt:
        return ""
    low = txt.lower().strip(":#- ")
    if low in _HEADER_KEYWORDS:
        return ""
    if re.fullmatch(r"[\d\s+\-().]+", txt):
        return ""
    if len(txt) > 100:
        txt = txt[:100].strip()
    return txt


def load_contacts_from_file(path: str, area_code: str = "") -> List[Dict[str, str]]:
    """Load unique normalized contacts [{'num': ..., 'name': ...}] from .csv, .xls, or .xlsx."""
    rows = _iter_rows_from_file(path)
    contacts: List[Dict[str, str]] = []
    index_by_num: Dict[str, int] = {}

    for row in rows:
        phone_positions = []
        for idx, cell in enumerate(row):
            norm = normalize_phone(cell, area_code)
            if norm:
                phone_positions.append((idx, norm))

        if not phone_positions:
            continue

        if len(phone_positions) == 1:
            p_idx, norm = phone_positions[0]
            guest_name = ""
            # Prefer non-phone text near the phone cell (left neighbor first, then any non-phone cell)
            candidate_indices = [i for i in range(len(row)) if i != p_idx]
            candidate_indices.sort(key=lambda i: (0 if i < p_idx else 1, abs(i - p_idx)))
            for c_idx in candidate_indices:
                cand = _clean_candidate_name(row[c_idx])
                if cand:
                    guest_name = cand
                    break
            if norm not in index_by_num:
                index_by_num[norm] = len(contacts)
                contacts.append({"num": norm, "name": guest_name})
            elif guest_name and not contacts[index_by_num[norm]]["name"]:
                contacts[index_by_num[norm]]["name"] = guest_name
        else:
            for _p_idx, norm in phone_positions:
                if norm not in index_by_num:
                    index_by_num[norm] = len(contacts)
                    contacts.append({"num": norm, "name": ""})

    return contacts


def load_numbers_from_file(path: str, area_code: str = "") -> List[str]:
    """Load unique normalized phone numbers from .csv, .xls, or .xlsx."""
    return [c["num"] for c in load_contacts_from_file(path, area_code)]


def load_contacts_from_lines(lines: List[str], area_code: str = "") -> List[Dict[str, str]]:
    """Load unique normalized contacts from manual text lines (supports optional names)."""
    contacts: List[Dict[str, str]] = []
    index_by_num: Dict[str, int] = {}

    for line in lines:
        raw_line = str(line or "").strip()
        if not raw_line:
            continue

        # First check delimiter-separated columns (tab, comma, semicolon, pipe)
        if any(sep in raw_line for sep in ("\t", ",", ";", "|")):
            parts = [p.strip() for p in re.split(r"[\t,;|]+", raw_line) if p.strip()]
            phone_parts = [(i, normalize_phone(p, area_code)) for i, p in enumerate(parts)]
            valid_phones = [(i, n) for i, n in phone_parts if n]
            if len(valid_phones) == 1:
                p_idx, norm = valid_phones[0]
                guest_name = ""
                for i, p in enumerate(parts):
                    if i == p_idx:
                        continue
                    cand = _clean_candidate_name(p)
                    if cand:
                        guest_name = cand
                        break
                if norm not in index_by_num:
                    index_by_num[norm] = len(contacts)
                    contacts.append({"num": norm, "name": guest_name})
                elif guest_name and not contacts[index_by_num[norm]]["name"]:
                    contacts[index_by_num[norm]]["name"] = guest_name
                continue
            elif len(valid_phones) > 1:
                for _i, norm in valid_phones:
                    if norm not in index_by_num:
                        index_by_num[norm] = len(contacts)
                        contacts.append({"num": norm, "name": ""})
                continue

        # Fallback: space-separated tokens (either multiple numbers or "Name 9876543210")
        tokens = [t.strip() for t in re.split(r"\s+", raw_line) if t.strip()]
        valid_tokens = [(i, normalize_phone(t, area_code)) for i, t in enumerate(tokens) if normalize_phone(t, area_code)]
        if len(valid_tokens) == 1:
            p_idx, norm = valid_tokens[0]
            non_phone_words = [t for i, t in enumerate(tokens) if i != p_idx]
            guest_name = _clean_candidate_name(" ".join(non_phone_words))
            if norm not in index_by_num:
                index_by_num[norm] = len(contacts)
                contacts.append({"num": norm, "name": guest_name})
            elif guest_name and not contacts[index_by_num[norm]]["name"]:
                contacts[index_by_num[norm]]["name"] = guest_name
        else:
            for _i, norm in valid_tokens:
                if norm not in index_by_num:
                    index_by_num[norm] = len(contacts)
                    contacts.append({"num": norm, "name": ""})

    return contacts


def load_numbers_from_lines(lines: List[str], area_code: str = "") -> List[str]:
    return [c["num"] for c in load_contacts_from_lines(lines, area_code)]


class ContactsStore:
    """Persistent SQLite storage for contact batches, guest names, WA availability, and selections."""

    def __init__(self, db_path: Optional[str] = None):
        from src.app_paths import get_temp_path
        self.db_path = db_path or get_temp_path("contacts.db")
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self.active_batch_id: Optional[int] = None
        self._init_schema()

    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contact_batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    source TEXT DEFAULT "",
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS saved_contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    num TEXT NOT NULL,
                    name TEXT DEFAULT "",
                    wa_status TEXT DEFAULT "unknown",
                    status TEXT DEFAULT "Pending",
                    res TEXT DEFAULT "pending",
                    selected INTEGER DEFAULT 1,
                    updated_at TEXT NOT NULL,
                    UNIQUE(batch_id, num)
                )
                """
            )
            conn.commit()

    def add_batch(self, batch_name: str, contacts: List[Any], source: str = "import") -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_batch = (batch_name or "").strip() or f"Batch {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        normalized_items: List[Tuple[str, str]] = []
        seen = set()
        for item in contacts:
            if isinstance(item, dict):
                num = str(item.get("num", "")).strip()
                name = str(item.get("name", "") or "").strip()
            else:
                num = str(item).strip()
                name = ""
            if num and num not in seen:
                seen.add(num)
                normalized_items.append((num, name))

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "INSERT INTO contact_batches (name, source, created_at) VALUES (?, ?, ?)",
                (clean_batch, source or "import", now),
            )
            batch_id = int(cur.lastrowid)

            # Reuse previously discovered WA availability or guest name if number already exists in store
            known_rows = conn.execute(
                "SELECT num, name, wa_status FROM saved_contacts WHERE wa_status != 'unknown' OR TRIM(name) != ''"
            ).fetchall()
            known_map: Dict[str, Tuple[str, str]] = {}
            for kr in known_rows:
                knum = kr["num"]
                prev_name, prev_wa = known_map.get(knum, ("", "unknown"))
                new_name = prev_name or (kr["name"] or "").strip()
                new_wa = prev_wa if prev_wa != "unknown" else (kr["wa_status"] or "unknown")
                known_map[knum] = (new_name, new_wa)

            rows_to_insert = []
            for num, name in normalized_items:
                known_name, known_wa = known_map.get(num, ("", "unknown"))
                final_name = name or known_name
                selected = 0 if known_wa == "not_available" else 1
                rows_to_insert.append(
                    (batch_id, num, final_name, known_wa, "Pending", "pending", selected, now)
                )

            conn.executemany(
                """
                INSERT OR IGNORE INTO saved_contacts
                    (batch_id, num, name, wa_status, status, res, selected, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
            conn.commit()

        self.active_batch_id = batch_id
        return batch_id

    def create_list(self, numbers: List[str], batch_name: str = "") -> int:
        return self.add_batch(batch_name or f"Batch {datetime.now().strftime('%Y-%m-%d %H:%M')}", numbers, source="list")

    def list_batches(self) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT
                    b.id,
                    b.name,
                    b.source,
                    b.created_at,
                    COUNT(c.id) AS total_count,
                    SUM(CASE WHEN c.wa_status = 'available' THEN 1 ELSE 0 END) AS available_count,
                    SUM(CASE WHEN c.wa_status = 'not_available' THEN 1 ELSE 0 END) AS not_available_count,
                    SUM(CASE WHEN c.selected = 1 THEN 1 ELSE 0 END) AS selected_count
                FROM contact_batches b
                LEFT JOIN saved_contacts c ON c.batch_id = b.id
                GROUP BY b.id
                ORDER BY b.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def fetch_contacts(self, batch_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            base_sql = (
                "SELECT c.id, c.batch_id, b.name AS batch_name, c.num, c.name, "
                "c.wa_status, c.status, c.res, c.selected, c.updated_at "
                "FROM saved_contacts c "
                "JOIN contact_batches b ON b.id = c.batch_id "
            )
            if batch_id is not None and int(batch_id) > 0:
                rows = conn.execute(
                    base_sql + "WHERE c.batch_id = ? ORDER BY c.id ASC",
                    (int(batch_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    base_sql + "ORDER BY c.batch_id DESC, c.id ASC"
                ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["selected"] = bool(d.get("selected", 1))
                result.append(d)
            return result

    def update_status(self, number: str, status_text: str, res_state: str):
        mapped_res = res_state
        if res_state == "☑":
            mapped_res = "success"
        elif res_state == "☒":
            mapped_res = "failed"
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE saved_contacts SET status = ?, res = ?, updated_at = ? WHERE num = ?",
                (status_text, mapped_res, now, str(number)),
            )
            conn.commit()

    def update_contact_info(self, number: str, wa_status: str, fetched_name: str = ""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_num = str(number)
        clean_name = (fetched_name or "").strip()
        with sqlite3.connect(self.db_path) as conn:
            if wa_status == "not_available":
                conn.execute(
                    "UPDATE saved_contacts SET wa_status = ?, selected = 0, updated_at = ? WHERE num = ?",
                    (wa_status, now, clean_num),
                )
            else:
                conn.execute(
                    "UPDATE saved_contacts SET wa_status = ?, updated_at = ? WHERE num = ?",
                    (wa_status, now, clean_num),
                )
            if clean_name:
                conn.execute(
                    "UPDATE saved_contacts SET name = ?, updated_at = ? "
                    "WHERE num = ? AND (name IS NULL OR TRIM(name) = '')",
                    (clean_name, now, clean_num),
                )
            conn.commit()

    def set_contact_selected(self, contact_id: int, selected: bool):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE saved_contacts SET selected = ? WHERE id = ?",
                (1 if selected else 0, int(contact_id)),
            )
            conn.commit()

    def set_contacts_selected(self, contact_ids: List[int], selected: bool):
        if not contact_ids:
            return
        val = 1 if selected else 0
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                "UPDATE saved_contacts SET selected = ? WHERE id = ?",
                [(val, int(cid)) for cid in contact_ids],
            )
            conn.commit()

    def delete_batch(self, batch_id: int):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM saved_contacts WHERE batch_id = ?", (int(batch_id),))
            conn.execute("DELETE FROM contact_batches WHERE id = ?", (int(batch_id),))
            conn.commit()

    def fetch_all(self) -> List[Tuple[str, str, str]]:
        return [(c["num"], c["status"], c["res"]) for c in self.fetch_contacts()]

    def clear(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM saved_contacts")
            conn.execute("DELETE FROM contact_batches")
            conn.commit()
        self.active_batch_id = None


class CampaignHistoryStore:
    """Persistent SQLite storage for campaigns and per-message send logs."""

    def __init__(self, db_path: Optional[str] = None):
        from src.app_paths import get_temp_path
        self.db_path = db_path or get_temp_path("campaigns.db")
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS campaigns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    message_text TEXT DEFAULT "",
                    image_path TEXT DEFAULT "",
                    total_count INTEGER DEFAULT 0,
                    success_count INTEGER DEFAULT 0,
                    failed_count INTEGER DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS campaign_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    campaign_id INTEGER NOT NULL,
                    sent_at TEXT NOT NULL,
                    number TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    message_text TEXT DEFAULT "",
                    image_path TEXT DEFAULT "",
                    status TEXT NOT NULL,
                    detail TEXT DEFAULT ""
                )
                """
            )
            conn.commit()

    def create_campaign(self, mode: str, message_text: str, image_path: str, total_count: int) -> int:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO campaigns (created_at, mode, message_text, image_path, total_count, success_count, failed_count)
                VALUES (?, ?, ?, ?, ?, 0, 0)
                """,
                (created_at, mode, message_text or "", image_path or "", int(total_count)),
            )
            conn.commit()
            return int(cur.lastrowid)

    def add_message(
        self,
        campaign_id: int,
        sent_at: str,
        number: str,
        mode: str,
        message_text: str,
        image_path: str,
        status: str,
        detail: str = "",
    ) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO campaign_messages
                    (campaign_id, sent_at, number, mode, message_text, image_path, status, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(campaign_id),
                    sent_at,
                    str(number),
                    mode,
                    message_text or "",
                    image_path or "",
                    status,
                    detail or "",
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def update_campaign_counts(self, campaign_id: int, success_count: int, failed_count: int):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE campaigns SET success_count = ?, failed_count = ? WHERE id = ?",
                (int(success_count), int(failed_count), int(campaign_id)),
            )
            conn.commit()

    def list_campaigns(self) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, created_at, mode, message_text, image_path, total_count, success_count, failed_count "
                "FROM campaigns ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def fetch_messages(self, campaign_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if campaign_id is not None and int(campaign_id) > 0:
                rows = conn.execute(
                    "SELECT id, campaign_id, sent_at, number, mode, message_text, image_path, status, detail "
                    "FROM campaign_messages WHERE campaign_id = ? ORDER BY id DESC",
                    (int(campaign_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, campaign_id, sent_at, number, mode, message_text, image_path, status, detail "
                    "FROM campaign_messages ORDER BY id DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def clear_history(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM campaign_messages")
            conn.execute("DELETE FROM campaigns")
            conn.commit()

