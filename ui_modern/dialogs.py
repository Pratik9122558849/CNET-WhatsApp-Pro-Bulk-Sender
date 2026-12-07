from datetime import datetime
import os
from typing import Dict, List, Optional
from PyQt5.QtCore import QRegExp, Qt
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ui_modern.data_utils import (
    load_contacts_from_file,
    load_contacts_from_lines,
    normalize_phone,
)
from ui_modern.i18n import Translator
from ui_modern.theme import build_app_icon


def show_alert(parent, title: str, message: str, kind: str = "info"):
    box = QMessageBox(parent)
    box.setWindowIcon(build_app_icon())
    box.setWindowTitle(title)
    box.setText(message)
    if kind == "warning":
        box.setIcon(QMessageBox.Warning)
    elif kind == "error":
        box.setIcon(QMessageBox.Critical)
    else:
        box.setIcon(QMessageBox.Information)
    box.setStandardButtons(QMessageBox.Ok)
    box.exec_()


class ImportNumbersDialog(QDialog):
    """Modern modal for importing contacts (phone + optional name) into a named batch."""

    def __init__(self, translator: Translator, area_code: str = "", parent=None):
        super().__init__(parent)
        self.tr = translator
        self.area_code = area_code
        self.loaded_numbers: List[str] = []
        self.loaded_contacts: List[Dict[str, str]] = []
        self.batch_name: str = ""
        self.import_source: str = "file"
        self.setModal(True)
        self.setMinimumSize(500, 430)
        self.setWindowTitle(self.tr.t("import_title"))
        self.setWindowIcon(build_app_icon())
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        title = QLabel(self.tr.t("import_title"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        batch_row = QVBoxLayout()
        batch_row.setSpacing(4)
        lbl_batch = QLabel(self.tr.t("batch_name_label"))
        lbl_batch.setStyleSheet("font-weight: 600;")
        self.batch_name_input = QLineEdit()
        self.batch_name_input.setPlaceholderText(self.tr.t("batch_name_placeholder"))
        batch_row.addWidget(lbl_batch)
        batch_row.addWidget(self.batch_name_input)
        root.addLayout(batch_row)

        tabs = QTabWidget()

        # Tab 1: File import
        file_tab = QWidget()
        file_layout = QVBoxLayout(file_tab)
        file_layout.setContentsMargins(6, 14, 6, 6)
        file_layout.setSpacing(14)

        drop_card = QFrame()
        drop_card.setProperty("card", True)
        drop_layout = QVBoxLayout(drop_card)
        drop_layout.setContentsMargins(20, 28, 20, 28)
        drop_layout.setSpacing(10)
        drop_layout.setAlignment(Qt.AlignCenter)

        file_hint = QLabel(self.tr.t("fi_label"))
        file_hint.setAlignment(Qt.AlignCenter)
        file_hint.setStyleSheet("font-size: 14px; font-weight: 600;")

        sub_hint = QLabel(self.tr.t("import_name_optional_hint"))
        sub_hint.setObjectName("MutedLabel")
        sub_hint.setAlignment(Qt.AlignCenter)
        sub_hint.setWordWrap(True)

        self.btn_pick_file = QPushButton(self.tr.t("fi_btn_importFile"))
        self.btn_pick_file.setProperty("variant", "primary")
        self.btn_pick_file.setCursor(Qt.PointingHandCursor)
        self.btn_pick_file.clicked.connect(self._on_pick_file)

        drop_layout.addWidget(file_hint)
        drop_layout.addWidget(sub_hint)
        drop_layout.addSpacing(6)
        drop_layout.addWidget(self.btn_pick_file, 0, Qt.AlignCenter)

        file_layout.addWidget(drop_card)
        file_layout.addStretch()

        # Tab 2: Manual paste
        manual_tab = QWidget()
        manual_layout = QVBoxLayout(manual_tab)
        manual_layout.setContentsMargins(6, 12, 6, 6)
        manual_layout.setSpacing(10)

        manual_lbl = QLabel(self.tr.t("fi_label_2"))
        manual_lbl.setStyleSheet("font-weight: 600;")

        self.manual_edit = QPlainTextEdit()
        self.manual_edit.setPlaceholderText(
            "Rahul Sharma, 919876543210\n919812345678\nPriya Patel, 919811223344"
        )
        self.manual_edit.textChanged.connect(self._update_manual_count)

        self.count_lbl = QLabel(f"0 {self.tr.t('manual_count_hint')}")
        self.count_lbl.setObjectName("MutedLabel")

        manual_actions = QHBoxLayout()
        manual_actions.addWidget(self.count_lbl)
        manual_actions.addStretch()

        self.btn_load_manual = QPushButton(self.tr.t("fi_btn_importManual"))
        self.btn_load_manual.setProperty("variant", "primary")
        self.btn_load_manual.setCursor(Qt.PointingHandCursor)
        self.btn_load_manual.clicked.connect(self._on_load_manual)
        manual_actions.addWidget(self.btn_load_manual)

        manual_layout.addWidget(manual_lbl)
        manual_layout.addWidget(self.manual_edit)
        manual_layout.addLayout(manual_actions)

        tabs.addTab(file_tab, self.tr.t("tab_import_file"))
        tabs.addTab(manual_tab, self.tr.t("tab_import_manual"))
        root.addWidget(tabs)

        footer = QHBoxLayout()
        footer.addStretch()
        btn_cancel = QPushButton(self.tr.t("btn_cancel"))
        btn_cancel.setProperty("variant", "ghost")
        btn_cancel.clicked.connect(self.reject)
        footer.addWidget(btn_cancel)
        root.addLayout(footer)

    def _update_manual_count(self):
        lines = [l for l in self.manual_edit.toPlainText().splitlines() if l.strip()]
        self.count_lbl.setText(f"{len(lines)} {self.tr.t('manual_count_hint')}")

    def _on_pick_file(self):
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        start_dir = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("fi_btn_importFile"),
            start_dir,
            "Contact Files (*.csv *.xlsx *.xls);;All Files (*)",
        )
        if not path:
            return
        try:
            contacts = load_contacts_from_file(path, self.area_code)
            if not contacts:
                show_alert(self, self.tr.t("import_title"), self.tr.t("listloader_err"), "warning")
                return
            self.loaded_contacts = contacts
            self.loaded_numbers = [c["num"] for c in contacts]
            default_batch = os.path.splitext(os.path.basename(path))[0]
            self.batch_name = self.batch_name_input.text().strip() or default_batch
            self.import_source = "file"
            self.accept()
        except Exception as exc:
            show_alert(self, self.tr.t("import_title"), f"{self.tr.t('listloader_err')}\n\n{exc}", "error")

    def _on_load_manual(self):
        raw = self.manual_edit.toPlainText().strip()
        if not raw:
            show_alert(self, self.tr.t("import_title"), self.tr.t("slctnums_err"), "warning")
            return
        contacts = load_contacts_from_lines(raw.splitlines(), self.area_code)
        if not contacts:
            show_alert(self, self.tr.t("import_title"), self.tr.t("num_load_err"), "warning")
            return
        self.loaded_contacts = contacts
        self.loaded_numbers = [c["num"] for c in contacts]
        default_batch = f"Manual {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        self.batch_name = self.batch_name_input.text().strip() or default_batch
        self.import_source = "manual"
        self.accept()


class GenerateNumbersDialog(QDialog):
    """Modern modal for generating sequential phone numbers."""

    def __init__(self, translator: Translator, area_code: str = "", parent=None):
        super().__init__(parent)
        self.tr = translator
        self.area_code = area_code
        self.generated_numbers: List[str] = []
        self.batch_name: str = ""
        self.setModal(True)
        self.setMinimumWidth(420)
        self.setWindowTitle(self.tr.t("generate_title"))
        self.setWindowIcon(build_app_icon())
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        title = QLabel(self.tr.t("generate_title"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        card = QFrame()
        card.setProperty("card", True)
        form = QVBoxLayout(card)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)

        num_validator = QRegExpValidator(QRegExp("^[0-9]+$"))

        lbl_batch = QLabel(self.tr.t("batch_name_label"))
        lbl_batch.setStyleSheet("font-weight: 600;")
        self.batch_name_input = QLineEdit()
        self.batch_name_input.setPlaceholderText(self.tr.t("batch_name_placeholder"))

        lbl_start = QLabel(self.tr.t("frm_label"))
        lbl_start.setStyleSheet("font-weight: 600;")
        self.start_input = QLineEdit()
        self.start_input.setValidator(num_validator)
        self.start_input.setMaxLength(15)
        self.start_input.setPlaceholderText("e.g. 9120000001")
        self.start_input.textChanged.connect(self._update_preview)

        lbl_count = QLabel(self.tr.t("frm_label_2"))
        lbl_count.setStyleSheet("font-weight: 600;")
        self.count_input = QLineEdit()
        self.count_input.setValidator(QRegExpValidator(QRegExp("^(?!0+$)[0-9]+$")))
        self.count_input.setMaxLength(5)
        self.count_input.setText("25")
        self.count_input.textChanged.connect(self._update_preview)

        self.preview_lbl = QLabel("")
        self.preview_lbl.setObjectName("MutedLabel")

        form.addWidget(lbl_batch)
        form.addWidget(self.batch_name_input)
        form.addWidget(lbl_start)
        form.addWidget(self.start_input)
        form.addWidget(lbl_count)
        form.addWidget(self.count_input)
        form.addWidget(self.preview_lbl)

        root.addWidget(card)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton(self.tr.t("btn_cancel"))
        btn_cancel.setProperty("variant", "ghost")
        btn_cancel.clicked.connect(self.reject)

        btn_ok = QPushButton(self.tr.t("frm_btn_g_ok"))
        btn_ok.setProperty("variant", "primary")
        btn_ok.setCursor(Qt.PointingHandCursor)
        btn_ok.clicked.connect(self._on_generate)

        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        root.addLayout(btns)
        self._update_preview()

    def _update_preview(self):
        start_txt = self.start_input.text().strip()
        cnt_txt = self.count_input.text().strip()
        if not start_txt or len(start_txt) < 9:
            self.preview_lbl.setText(f"{self.tr.t('generate_preview')}: —")
            return
        count = int(cnt_txt) if cnt_txt else 10
        start_num = int(start_txt)
        end_num = start_num + max(1, count) - 1
        first_norm = normalize_phone(str(start_num), self.area_code)
        last_norm = normalize_phone(str(end_num), self.area_code)
        self.preview_lbl.setText(f"{self.tr.t('generate_preview')}: {first_norm}  →  {last_norm} ({count})")

    def _on_generate(self):
        start_txt = self.start_input.text().strip()
        if not start_txt:
            show_alert(self, self.tr.t("generate_title"), self.tr.t("generate_err"), "warning")
            return
        if len(start_txt) < 9:
            show_alert(self, self.tr.t("generate_title"), self.tr.t("num_valid"), "warning")
            return
        count = int(self.count_input.text().strip() or "10")
        start_val = int(start_txt)
        nums = []
        for offset in range(count):
            norm = normalize_phone(str(start_val + offset), self.area_code)
            if norm:
                nums.append(norm)
        self.generated_numbers = nums
        default_batch = f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        self.batch_name = self.batch_name_input.text().strip() or default_batch
        self.accept()


class AccountsDialog(QDialog):
    """Session cache manager for stored WhatsApp Web profiles in temp/cache."""

    def __init__(self, translator: Translator, cache_dir: Optional[str] = None, parent=None):
        super().__init__(parent)
        from src.app_paths import get_temp_path
        self.tr = translator
        self.cache_dir = cache_dir or get_temp_path("cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.setModal(True)
        self.setMinimumSize(440, 340)
        self.setWindowTitle(self.tr.t("sessions_title"))
        self.setWindowIcon(build_app_icon())
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        title = QLabel(self.tr.t("sessions_title"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        desc = QLabel(self.tr.t("sessions_desc"))
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        root.addWidget(desc)

        self.list_widget = QListWidget()
        root.addWidget(self.list_widget)

        self.empty_lbl = QLabel(self.tr.t("no_sessions"))
        self.empty_lbl.setObjectName("MutedLabel")
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_lbl)

        row = QHBoxLayout()
        self.btn_delete = QPushButton(self.tr.t("delete_selected"))
        self.btn_delete.setProperty("variant", "danger")
        self.btn_delete.clicked.connect(self._delete_selected)

        btn_close = QPushButton(self.tr.t("close"))
        btn_close.setProperty("variant", "ghost")
        btn_close.clicked.connect(self.accept)

        row.addWidget(self.btn_delete)
        row.addStretch()
        row.addWidget(btn_close)
        root.addLayout(row)

    def _refresh(self):
        from src.app_paths import get_temp_path
        self.list_widget.clear()
        items = []
        chrome_profile = get_temp_path("chrome_profile")
        if os.path.isdir(chrome_profile):
            items.append("Chrome Persistent Session (temp/chrome_profile)")
        files = sorted(f for f in os.listdir(self.cache_dir) if not f.startswith("."))
        items.extend(files)
        self.list_widget.addItems(items)
        has_items = len(items) > 0
        self.list_widget.setVisible(has_items)
        self.empty_lbl.setVisible(not has_items)
        self.btn_delete.setEnabled(has_items)

    def _delete_selected(self):
        from src.app_paths import get_temp_path
        item = self.list_widget.currentItem()
        if not item:
            return
        label = item.text()
        if label.startswith("Chrome Persistent Session"):
            import shutil
            chrome_profile = get_temp_path("chrome_profile")
            try:
                if os.path.isdir(chrome_profile):
                    shutil.rmtree(chrome_profile)
            except OSError:
                pass
        else:
            target = os.path.join(self.cache_dir, label)
            try:
                if os.path.isfile(target):
                    os.remove(target)
            except OSError:
                pass
        self._refresh()
