import csv
import os
import time
from datetime import datetime
from typing import List, Optional

from PyQt5.QtCore import QRegExp, Qt, QTimer, QUrl
from PyQt5.QtGui import QDesktopServices, QPixmap, QRegExpValidator
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTableView,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from appLog import log
from browserCtrl import Web
from src.app_paths import get_logs_dir
from ui_modern.data_utils import CampaignHistoryStore, ContactsStore
from ui_modern.dialogs import (
    AccountsDialog,
    GenerateNumbersDialog,
    ImportNumbersDialog,
    show_alert,
)
from ui_modern.i18n import Translator
from ui_modern.theme import build_app_icon, get_stylesheet, render_app_logo_pixmap
from ui_modern.widgets import (
    CampaignMessagesFilterProxyModel,
    CampaignMessagesTableModel,
    ContactsFilterProxyModel,
    ContactsTableModel,
    DonutProgressChart,
    StatCard,
    StatusPill,
)


def _format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hrs, rem = divmod(seconds, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


class ModernMainWindow(QMainWindow):
    VERSION = "1.0"

    def __init__(self):
        super().__init__()
        self.tr = Translator()
        self.current_theme = "dark"
        self.store = ContactsStore()
        self.history_store = CampaignHistoryStore()
        self.worker: Web = None
        self.selected_image_path = ""
        self._active_campaign_id = None
        self._campaign_total = 0
        self._campaign_processed = 0
        self._campaign_success = 0
        self._campaign_failed = 0
        self._active_elapsed_sec = 0.0
        self._last_tick_ts = None
        self._is_running = False
        self._is_paused = False
        self._current_status_key = "idle"

        self.setWindowTitle(f"{self.tr.t('app_title')}  v{self.VERSION}")
        self.setWindowIcon(build_app_icon())
        # Keep the window usable on smaller displays; it opens maximized in main.py.
        self.resize(1000, 680)
        self.setMinimumSize(820, 560)

        self.contacts_model = ContactsTableModel()
        self.contacts_model.selection_toggled.connect(self._on_contact_selection_toggled)
        self.proxy_model = ContactsFilterProxyModel()
        self.proxy_model.setSourceModel(self.contacts_model)

        self.contacts_proxy_page = ContactsFilterProxyModel()
        self.contacts_proxy_page.setSourceModel(self.contacts_model)

        self.campaign_history_model = CampaignMessagesTableModel()
        self.campaign_history_proxy = CampaignMessagesFilterProxyModel()
        self.campaign_history_proxy.setSourceModel(self.campaign_history_model)

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._on_timer_tick)

        self._build_ui()
        self._apply_theme("dark")
        self._apply_translations()
        self._reload_saved_contacts()
        self._refresh_stats_ui()
        self._reload_campaign_history()

    # ------------------------------------------------------------------ UI Construction
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Left Navigation Sidebar
        self.sidebar = self._build_sidebar()
        root_layout.addWidget(self.sidebar)

        # 2. Right Content Area (Header + Stacked Pages)
        right_col = QWidget()
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.header_bar = self._build_header_bar()
        right_layout.addWidget(self.header_bar)

        self.pages = QStackedWidget()
        self.page_campaigns = self._build_campaigns_page()
        self.page_campaign_history = self._build_campaign_history_page()
        self.page_contacts = self._build_contacts_page()
        self.page_logs = self._build_logs_page()
        self.page_credits = self._build_credits_page()

        self.pages.addWidget(self._page_scroll_area(self.page_campaigns))
        self.pages.addWidget(self._page_scroll_area(self.page_campaign_history))
        self.pages.addWidget(self._page_scroll_area(self.page_contacts))
        self.pages.addWidget(self._page_scroll_area(self.page_logs))
        self.pages.addWidget(self.page_credits)  # Credits page already scrolls.
        right_layout.addWidget(self.pages, 1)

        root_layout.addWidget(right_col, 1)

    @staticmethod
    def _page_scroll_area(page: QWidget) -> QScrollArea:
        """Let each page shrink to the available tab area and scroll when content overflows."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setStyleSheet("background: transparent;")
        page.setMinimumSize(0, 0)
        scroll.setWidget(page)
        return scroll

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(205)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        # Brand Header with Logo
        brand_card = QFrame()
        brand_card.setProperty("card", True)
        brand_row = QHBoxLayout(brand_card)
        brand_row.setContentsMargins(10, 10, 10, 10)
        brand_row.setSpacing(8)

        icon_lbl = QLabel()
        logo_pix = render_app_logo_pixmap(96)
        logo_pix.setDevicePixelRatio(2.0)
        icon_lbl.setPixmap(logo_pix)
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setAlignment(Qt.AlignCenter)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(3)
        self.lbl_brand = QLabel(self.tr.t("brand_name"))
        self.lbl_brand.setObjectName("BrandTitle")
        self.lbl_brand.setWordWrap(True)
        self.lbl_brand.setStyleSheet("font-size: 12px; font-weight: 800;")

        sub_row = QHBoxLayout()
        sub_row.setSpacing(4)
        self.lbl_brand_sub = QLabel(self.tr.t("brand_sub"))
        self.lbl_brand_sub.setObjectName("MutedLabel")
        self.lbl_brand_sub.setStyleSheet("font-size: 10px; font-weight: 600;")
        self.lbl_version = QLabel(f"v{self.VERSION}")
        self.lbl_version.setObjectName("VersionPill")
        self.lbl_version.setFixedWidth(36)
        self.lbl_version.setAlignment(Qt.AlignCenter)
        sub_row.addWidget(self.lbl_brand_sub)
        sub_row.addWidget(self.lbl_version)
        sub_row.addStretch()

        brand_text_col.addWidget(self.lbl_brand)
        brand_text_col.addLayout(sub_row)

        brand_row.addWidget(icon_lbl)
        brand_row.addLayout(brand_text_col, 1)
        layout.addWidget(brand_card)
        layout.addSpacing(10)

        # Navigation Buttons
        self.nav_buttons: List[QPushButton] = []
        self.btn_nav_dashboard = QPushButton("  " + self.tr.t("nav_dashboard"))
        self.btn_nav_campaigns = QPushButton("  " + self.tr.t("nav_campaigns"))
        self.btn_nav_contacts = QPushButton("  " + self.tr.t("nav_contacts"))
        self.btn_nav_logs = QPushButton("  " + self.tr.t("nav_logs"))
        self.btn_nav_credits = QPushButton("  " + self.tr.t("nav_credits"))

        for idx, btn in enumerate(
            [
                self.btn_nav_dashboard,
                self.btn_nav_campaigns,
                self.btn_nav_contacts,
                self.btn_nav_logs,
                self.btn_nav_credits,
            ]
        ):
            btn.setProperty("nav", True)
            btn.setProperty("active", idx == 0)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_page(i))
            self.nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        # Settings / Utility Card at Bottom of Sidebar
        settings_card = QFrame()
        settings_card.setProperty("card", True)
        sc_layout = QVBoxLayout(settings_card)
        sc_layout.setContentsMargins(12, 12, 12, 12)
        sc_layout.setSpacing(10)

        self.lbl_area_code = QLabel(self.tr.t("country_code"))
        self.lbl_area_code.setObjectName("MutedLabel")
        self.area_code_input = QLineEdit()
        self.area_code_input.setPlaceholderText("+98 / +1 / +91")
        self.area_code_input.setMaxLength(6)
        self.area_code_input.setValidator(QRegExpValidator(QRegExp("^[0-9+]*$")))

        self.lang_combo = QComboBox()
        for code in self.tr.languages:
            label = "English (EN)" if code == "en" else "हिन्दी (HI)"
            self.lang_combo.addItem(label, code)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)

        self.btn_theme = QPushButton()
        self.btn_theme.setProperty("variant", "ghost")
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.clicked.connect(self._toggle_theme)

        self.btn_sessions = QPushButton(self.tr.t("btn_acclist"))
        self.btn_sessions.setProperty("variant", "ghost")
        self.btn_sessions.setCursor(Qt.PointingHandCursor)
        self.btn_sessions.clicked.connect(self._open_accounts_dialog)

        sc_layout.addWidget(self.lbl_area_code)
        sc_layout.addWidget(self.area_code_input)
        sc_layout.addWidget(self.lang_combo)
        sc_layout.addWidget(self.btn_theme)
        sc_layout.addWidget(self.btn_sessions)

        layout.addWidget(settings_card)
        return sidebar

    def _build_header_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("HeaderBar")
        bar.setMinimumHeight(64)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.lbl_page_title = QLabel()
        self.lbl_page_title.setObjectName("PageTitle")
        self.lbl_page_sub = QLabel()
        self.lbl_page_sub.setObjectName("PageSubtitle")
        title_col.addWidget(self.lbl_page_title)
        title_col.addWidget(self.lbl_page_sub)

        layout.addLayout(title_col)
        layout.addStretch()

        self.status_pill = StatusPill("Idle", "idle")
        layout.addWidget(self.status_pill)

        self.btn_hdr_import = QPushButton(self.tr.t("btn_import"))
        self.btn_hdr_import.setCursor(Qt.PointingHandCursor)
        self.btn_hdr_import.clicked.connect(self._open_import_dialog)

        self.btn_hdr_generate = QPushButton(self.tr.t("btn_gnarate"))
        self.btn_hdr_generate.setCursor(Qt.PointingHandCursor)
        self.btn_hdr_generate.clicked.connect(self._open_generate_dialog)

        self.btn_hdr_export = QPushButton(self.tr.t("btn_export"))
        self.btn_hdr_export.setCursor(Qt.PointingHandCursor)
        export_menu = QMenu(self)
        self.act_export_all = export_menu.addAction(self.tr.t("export_all"), lambda: self._export_csv("all"))
        self.act_export_ok = export_menu.addAction(self.tr.t("export_success"), lambda: self._export_csv("success"))
        self.act_export_fail = export_menu.addAction(self.tr.t("export_failed"), lambda: self._export_csv("failed"))
        self.btn_hdr_export.setMenu(export_menu)

        layout.addWidget(self.btn_hdr_import)
        layout.addWidget(self.btn_hdr_generate)
        layout.addWidget(self.btn_hdr_export)
        return bar

    def _build_campaigns_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        # Row 1: 4 KPI StatCards + Donut Chart Card
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(8)

        self.card_total = StatCard("Total", "Contacts loaded", "#3B82F6")
        self.card_reviewed = StatCard("Reviewed", "Processed so far", "#8B5CF6")
        self.card_success = StatCard("Successful", "Valid / Delivered", "#10B981")
        self.card_failed = StatCard("Unsuccessful", "Invalid / Failed", "#EF4444")

        for c in (self.card_total, self.card_reviewed, self.card_success, self.card_failed):
            kpi_row.addWidget(c, 1)

        donut_card = QFrame()
        donut_card.setProperty("card", True)
        donut_layout = QHBoxLayout(donut_card)
        donut_layout.setContentsMargins(12, 8, 14, 8)
        self.donut_chart = DonutProgressChart()
        donut_layout.addWidget(self.donut_chart, 0, Qt.AlignCenter)
        kpi_row.addWidget(donut_card)

        layout.addLayout(kpi_row)

        # Row 2: Live Campaign Progress & Controls Bar
        progress_card = QFrame()
        progress_card.setProperty("card", True)
        p_layout = QVBoxLayout(progress_card)
        p_layout.setContentsMargins(12, 8, 12, 8)
        p_layout.setSpacing(6)

        p_top = QHBoxLayout()
        self.lbl_progress_title = QLabel(self.tr.t("progress_title"))
        self.lbl_progress_title.setObjectName("SectionTitle")

        self.lbl_progress_metrics = QLabel("0 / 0   •   Elapsed: 00:00   •   ETA: --:--   •   Speed: 0.0 /min")
        self.lbl_progress_metrics.setObjectName("MutedLabel")

        p_top.addWidget(self.lbl_progress_title)
        p_top.addStretch()
        p_top.addWidget(self.lbl_progress_metrics)
        p_layout.addLayout(p_top)

        p_bottom = QHBoxLayout()
        p_bottom.setSpacing(12)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("CampaignProgressBar")
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(12)

        self.btn_start = QPushButton("▶  " + self.tr.t("btn_start"))
        self.btn_start.setObjectName("CampaignStartButton")
        self.btn_start.setProperty("variant", "primary")
        self.btn_start.setCursor(Qt.PointingHandCursor)
        self.btn_start.setMinimumWidth(115)
        self.btn_start.clicked.connect(self._on_start_campaign)

        self.btn_pause = QPushButton("⏸  " + self.tr.t("pause"))
        self.btn_pause.setObjectName("CampaignPauseButton")
        self.btn_pause.setProperty("variant", "warning")
        self.btn_pause.setCursor(Qt.PointingHandCursor)
        self.btn_pause.setEnabled(False)
        self.btn_pause.setMinimumWidth(110)
        self.btn_pause.clicked.connect(self._on_pause_resume)

        self.btn_stop = QPushButton("■  " + self.tr.t("btn_stop"))
        self.btn_stop.setObjectName("CampaignStopButton")
        self.btn_stop.setProperty("variant", "danger")
        self.btn_stop.setCursor(Qt.PointingHandCursor)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setMinimumWidth(100)
        self.btn_stop.clicked.connect(self._on_stop_campaign)

        p_bottom.addWidget(self.progress_bar, 1)
        p_bottom.addWidget(self.btn_start)
        p_bottom.addWidget(self.btn_pause)
        p_bottom.addWidget(self.btn_stop)
        p_layout.addLayout(p_bottom)

        layout.addWidget(progress_card)

        # Row 3: Two-Column Workspace Splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)

        # Left Panel: Campaign Mode & Message Composer
        composer_card = QFrame()
        composer_card.setProperty("card", True)
        comp_layout = QVBoxLayout(composer_card)
        comp_layout.setContentsMargins(12, 10, 12, 10)
        comp_layout.setSpacing(6)

        self.mode_tabs = QTabWidget()

        # Tab 0: Number Check
        tab_check = QWidget()
        tc_layout = QVBoxLayout(tab_check)
        tc_layout.setContentsMargins(4, 10, 4, 4)
        tc_layout.setSpacing(10)
        info_box = QFrame()
        info_box.setProperty("card", True)
        ib_layout = QVBoxLayout(info_box)
        ib_layout.setContentsMargins(16, 16, 16, 16)
        self.lbl_check_desc = QLabel(self.tr.t("textBrowser"))
        self.lbl_check_desc.setWordWrap(True)
        self.lbl_check_desc.setStyleSheet("font-size: 13px; line-height: 1.5;")
        ib_layout.addWidget(self.lbl_check_desc)
        tc_layout.addWidget(info_box)
        tc_layout.addStretch()

        # Tab 1: Text Message
        tab_msg = QWidget()
        tm_layout = QVBoxLayout(tab_msg)
        tm_layout.setContentsMargins(4, 8, 4, 4)
        tm_layout.setSpacing(8)

        self.lbl_msg_body = QLabel(self.tr.t("label"))
        self.lbl_msg_body.setStyleSheet("font-weight: 600;")
        self.msg_editor = QTextEdit()
        self.msg_editor.setPlaceholderText(self.tr.t("textMSG"))
        self.msg_editor.textChanged.connect(self._update_char_count)

        self.lbl_char_count = QLabel(f"0 {self.tr.t('chars_count')}")
        self.lbl_char_count.setObjectName("MutedLabel")

        delay_row_m = QHBoxLayout()
        self.lbl_delay_m = QLabel(self.tr.t("label_2"))
        self.lbl_delay_m.setObjectName("MutedLabel")
        self.sleep_min_msg = QLineEdit("3")
        self.sleep_min_msg.setFixedWidth(56)
        self.sleep_min_msg.setAlignment(Qt.AlignCenter)
        self.sleep_min_msg.setValidator(QRegExpValidator(QRegExp("^(?!0+$)[0-9]{1,4}$")))
        self.lbl_and_m = QLabel(self.tr.t("label_3"))
        self.lbl_and_m.setObjectName("MutedLabel")
        self.sleep_max_msg = QLineEdit("6")
        self.sleep_max_msg.setFixedWidth(56)
        self.sleep_max_msg.setAlignment(Qt.AlignCenter)
        self.sleep_max_msg.setValidator(QRegExpValidator(QRegExp("^(?!0+$)[0-9]{1,4}$")))
        self.lbl_sec_m = QLabel(self.tr.t("delay_sec"))
        self.lbl_sec_m.setObjectName("MutedLabel")
        delay_row_m.addWidget(self.lbl_delay_m)
        delay_row_m.addStretch()
        delay_row_m.addWidget(self.sleep_min_msg)
        delay_row_m.addWidget(self.lbl_and_m)
        delay_row_m.addWidget(self.sleep_max_msg)
        delay_row_m.addWidget(self.lbl_sec_m)

        tm_layout.addWidget(self.lbl_msg_body)
        tm_layout.addWidget(self.msg_editor, 1)
        tm_layout.addWidget(self.lbl_char_count)
        tm_layout.addLayout(delay_row_m)

        # Tab 2: Image + Caption
        tab_img = QWidget()
        ti_layout = QVBoxLayout(tab_img)
        ti_layout.setContentsMargins(4, 8, 4, 4)
        ti_layout.setSpacing(8)

        img_picker_row = QHBoxLayout()
        img_picker_row.setSpacing(12)

        self.img_preview = QLabel("IMG")
        self.img_preview.setFixedSize(72, 72)
        self.img_preview.setAlignment(Qt.AlignCenter)
        self.img_preview.setStyleSheet("border: 1px dashed #475569; border-radius: 8px; font-weight: 700;")

        img_info_col = QVBoxLayout()
        self.lbl_img_name = QLabel(self.tr.t("no_image_selected"))
        self.lbl_img_name.setObjectName("MutedLabel")
        self.lbl_img_name.setWordWrap(True)
        self.btn_pick_img = QPushButton(self.tr.t("btn_img"))
        self.btn_pick_img.setCursor(Qt.PointingHandCursor)
        self.btn_pick_img.clicked.connect(self._on_pick_image)
        img_info_col.addWidget(self.lbl_img_name)
        img_info_col.addWidget(self.btn_pick_img, 0, Qt.AlignLeft)

        img_picker_row.addWidget(self.img_preview)
        img_picker_row.addLayout(img_info_col, 1)

        self.lbl_caption = QLabel(self.tr.t("label_caption"))
        self.lbl_caption.setStyleSheet("font-weight: 600;")
        self.caption_editor = QTextEdit()
        self.caption_editor.setPlaceholderText(self.tr.t("caption_ttp"))

        delay_row_i = QHBoxLayout()
        self.lbl_delay_i = QLabel(self.tr.t("label_11"))
        self.lbl_delay_i.setObjectName("MutedLabel")
        self.sleep_min_img = QLineEdit("3")
        self.sleep_min_img.setFixedWidth(56)
        self.sleep_min_img.setAlignment(Qt.AlignCenter)
        self.sleep_min_img.setValidator(QRegExpValidator(QRegExp("^(?!0+$)[0-9]{1,4}$")))
        self.lbl_and_i = QLabel(self.tr.t("label_10"))
        self.lbl_and_i.setObjectName("MutedLabel")
        self.sleep_max_img = QLineEdit("6")
        self.sleep_max_img.setFixedWidth(56)
        self.sleep_max_img.setAlignment(Qt.AlignCenter)
        self.sleep_max_img.setValidator(QRegExpValidator(QRegExp("^(?!0+$)[0-9]{1,4}$")))
        self.lbl_sec_i = QLabel(self.tr.t("delay_sec"))
        self.lbl_sec_i.setObjectName("MutedLabel")
        delay_row_i.addWidget(self.lbl_delay_i)
        delay_row_i.addStretch()
        delay_row_i.addWidget(self.sleep_min_img)
        delay_row_i.addWidget(self.lbl_and_i)
        delay_row_i.addWidget(self.sleep_max_img)
        delay_row_i.addWidget(self.lbl_sec_i)

        ti_layout.addLayout(img_picker_row)
        ti_layout.addWidget(self.lbl_caption)
        ti_layout.addWidget(self.caption_editor, 1)
        ti_layout.addLayout(delay_row_i)

        self.mode_tabs.addTab(tab_check, self.tr.t("start_tab_a"))
        self.mode_tabs.addTab(tab_msg, self.tr.t("start_tab_m"))
        self.mode_tabs.addTab(tab_img, self.tr.t("start_tab_i"))

        self.chk_remember = QCheckBox(self.tr.t("remember_session"))
        self.chk_remember.setChecked(True)

        comp_layout.addWidget(self.mode_tabs, 1)
        comp_layout.addWidget(self.chk_remember)

        # Right Panel: Live Contacts Results + Smart Selection + Compact Log Feed
        results_card = QFrame()
        results_card.setProperty("card", True)
        res_layout = QVBoxLayout(results_card)
        res_layout.setContentsMargins(12, 10, 12, 10)
        res_layout.setSpacing(6)

        batch_bar = QHBoxLayout()
        batch_bar.setSpacing(6)
        self.dash_batch_combo = QComboBox()
        self.dash_batch_combo.setMinimumWidth(190)
        self.dash_batch_combo.currentIndexChanged.connect(self._on_dash_batch_selected)

        self.btn_dash_select_all = QPushButton(self.tr.t("select_all_visible"))
        self.btn_dash_select_all.setProperty("variant", "ghost")
        self.btn_dash_select_all.setCursor(Qt.PointingHandCursor)
        self.btn_dash_select_all.clicked.connect(lambda: self._select_visible_contacts(self.proxy_model, "all"))

        self.btn_dash_deselect_all = QPushButton(self.tr.t("deselect_all_visible"))
        self.btn_dash_deselect_all.setProperty("variant", "ghost")
        self.btn_dash_deselect_all.setCursor(Qt.PointingHandCursor)
        self.btn_dash_deselect_all.clicked.connect(lambda: self._select_visible_contacts(self.proxy_model, "none"))

        self.btn_dash_select_wa = QPushButton(self.tr.t("select_wa_available"))
        self.btn_dash_select_wa.setProperty("variant", "ghost")
        self.btn_dash_select_wa.setCursor(Qt.PointingHandCursor)
        self.btn_dash_select_wa.clicked.connect(lambda: self._select_visible_contacts(self.proxy_model, "wa_available"))

        self.lbl_dash_selection = QLabel("Checked: 0")
        self.lbl_dash_selection.setObjectName("MutedLabel")

        batch_bar.addWidget(self.dash_batch_combo, 1)
        batch_bar.addWidget(self.btn_dash_select_all)
        batch_bar.addWidget(self.btn_dash_deselect_all)
        batch_bar.addWidget(self.btn_dash_select_wa)
        batch_bar.addWidget(self.lbl_dash_selection)
        res_layout.addLayout(batch_bar)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.filter_chips = {}
        for key in ("all", "selected", "available", "pending", "success", "failed"):
            chip = QPushButton(self.tr.t(f"filter_{key}"))
            chip.setProperty("chip", True)
            chip.setProperty("active", key == "all")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, k=key: self._set_status_filter(k))
            self.filter_chips[key] = chip
            filter_row.addWidget(chip)

        filter_row.addStretch()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(self.tr.t("search_contacts_placeholder"))
        self.search_input.setMaximumWidth(200)
        self.search_input.textChanged.connect(self.proxy_model.set_search_text)
        filter_row.addWidget(self.search_input)

        res_layout.addLayout(filter_row)

        self.table_campaign = QTableView()
        self.table_campaign.setModel(self.proxy_model)
        self.table_campaign.setAlternatingRowColors(True)
        self.table_campaign.setSelectionBehavior(QTableView.SelectRows)
        self.table_campaign.verticalHeader().setVisible(False)
        self.table_campaign.verticalHeader().setDefaultSectionSize(29)
        self.table_campaign.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table_campaign.setColumnWidth(0, 38)
        self.table_campaign.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_campaign.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_campaign.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table_campaign.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table_campaign.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        res_layout.addWidget(self.table_campaign, 3)

        self.mini_log_box = QPlainTextEdit()
        self.mini_log_box.setObjectName("LogConsole")
        self.mini_log_box.setReadOnly(True)
        self.mini_log_box.setMaximumHeight(110)
        res_layout.addWidget(self.mini_log_box, 1)

        splitter.addWidget(composer_card)
        splitter.addWidget(results_card)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)
        layout.addWidget(splitter, 1)

        return page

    def _build_campaign_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        # Toolbar & Filters Card
        toolbar_card = QFrame()
        toolbar_card.setProperty("card", True)
        tb_col = QVBoxLayout(toolbar_card)
        tb_col.setContentsMargins(14, 12, 14, 12)
        tb_col.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        self.camp_run_combo = QComboBox()
        self.camp_run_combo.setMinimumWidth(250)
        self.camp_run_combo.currentIndexChanged.connect(self._on_campaign_run_selected)

        self.camp_search_input = QLineEdit()
        self.camp_search_input.setPlaceholderText(self.tr.t("camp_search_placeholder"))
        self.camp_search_input.textChanged.connect(self.campaign_history_proxy.set_search_text)

        self.btn_camp_export = QPushButton(self.tr.t("camp_export_csv"))
        self.btn_camp_export.setProperty("variant", "primary")
        self.btn_camp_export.setCursor(Qt.PointingHandCursor)
        self.btn_camp_export.clicked.connect(self._export_campaign_history_csv)

        self.btn_camp_clear = QPushButton(self.tr.t("camp_clear_history"))
        self.btn_camp_clear.setProperty("variant", "danger")
        self.btn_camp_clear.setCursor(Qt.PointingHandCursor)
        self.btn_camp_clear.clicked.connect(self._clear_campaign_history)

        top_row.addWidget(self.camp_run_combo)
        top_row.addWidget(self.camp_search_input, 1)
        top_row.addWidget(self.btn_camp_export)
        top_row.addWidget(self.btn_camp_clear)
        tb_col.addLayout(top_row)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.camp_filter_chips = {}
        for key in ("all", "double_tick", "single_tick", "sent", "error"):
            chip = QPushButton(self.tr.t(f"camp_filter_{key}"))
            chip.setProperty("chip", True)
            chip.setProperty("active", key == "all")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, k=key: self._set_campaign_history_filter(k))
            self.camp_filter_chips[key] = chip
            filter_row.addWidget(chip)

        filter_row.addStretch()
        self.lbl_camp_stats = QLabel("0 messages")
        self.lbl_camp_stats.setObjectName("MutedLabel")
        filter_row.addWidget(self.lbl_camp_stats)
        tb_col.addLayout(filter_row)

        layout.addWidget(toolbar_card)

        # Vertical Splitter: Stored Messages Table + Message/Image Detail Inspector
        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(8)

        table_card = QFrame()
        table_card.setProperty("card", True)
        tc_layout = QVBoxLayout(table_card)
        tc_layout.setContentsMargins(14, 12, 14, 12)

        self.table_campaign_history = QTableView()
        self.table_campaign_history.setModel(self.campaign_history_proxy)
        self.table_campaign_history.setAlternatingRowColors(True)
        self.table_campaign_history.setSelectionBehavior(QTableView.SelectRows)
        self.table_campaign_history.setSelectionMode(QTableView.SingleSelection)
        self.table_campaign_history.verticalHeader().setVisible(False)
        self.table_campaign_history.verticalHeader().setDefaultSectionSize(36)
        self.table_campaign_history.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table_campaign_history.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_campaign_history.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_campaign_history.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table_campaign_history.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table_campaign_history.selectionModel().currentRowChanged.connect(
            self._on_campaign_history_row_selected
        )
        tc_layout.addWidget(self.table_campaign_history)

        detail_card = QFrame()
        detail_card.setProperty("card", True)
        detail_layout = QHBoxLayout(detail_card)
        detail_layout.setContentsMargins(16, 12, 16, 12)
        detail_layout.setSpacing(16)

        detail_left = QVBoxLayout()
        detail_left.setSpacing(6)
        self.lbl_camp_detail_title = QLabel(self.tr.t("camp_detail_title"))
        self.lbl_camp_detail_title.setObjectName("SectionTitle")
        self.lbl_camp_detail_meta = QLabel(self.tr.t("camp_detail_empty"))
        self.lbl_camp_detail_meta.setObjectName("MutedLabel")
        self.lbl_camp_detail_meta.setWordWrap(True)

        self.camp_detail_text = QPlainTextEdit()
        self.camp_detail_text.setReadOnly(True)
        self.camp_detail_text.setMaximumHeight(110)

        detail_left.addWidget(self.lbl_camp_detail_title)
        detail_left.addWidget(self.lbl_camp_detail_meta)
        detail_left.addWidget(self.camp_detail_text, 1)

        detail_right = QVBoxLayout()
        detail_right.setSpacing(6)
        self.camp_detail_img = QLabel("No Image")
        self.camp_detail_img.setFixedSize(148, 110)
        self.camp_detail_img.setAlignment(Qt.AlignCenter)
        self.camp_detail_img.setStyleSheet(
            "border: 1px dashed #475569; border-radius: 8px; font-size: 11.5px;"
        )
        self.lbl_camp_detail_img_name = QLabel("")
        self.lbl_camp_detail_img_name.setObjectName("MutedLabel")
        self.lbl_camp_detail_img_name.setAlignment(Qt.AlignCenter)
        self.lbl_camp_detail_img_name.setMaximumWidth(148)
        self.lbl_camp_detail_img_name.setWordWrap(True)

        detail_right.addWidget(self.camp_detail_img, 0, Qt.AlignCenter)
        detail_right.addWidget(self.lbl_camp_detail_img_name, 0, Qt.AlignCenter)

        detail_layout.addLayout(detail_left, 1)
        detail_layout.addLayout(detail_right)

        splitter.addWidget(table_card)
        splitter.addWidget(detail_card)
        splitter.setStretchFactor(0, 7)
        splitter.setStretchFactor(1, 3)
        layout.addWidget(splitter, 1)

        return page

    def _build_contacts_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        toolbar_card = QFrame()
        toolbar_card.setProperty("card", True)
        tb_col = QVBoxLayout(toolbar_card)
        tb_col.setContentsMargins(14, 10, 14, 10)
        tb_col.setSpacing(8)

        tb_layout = QHBoxLayout()
        tb_layout.setSpacing(8)

        self.btn_c_import = QPushButton(self.tr.t("btn_import"))
        self.btn_c_import.setProperty("variant", "primary")
        self.btn_c_import.setCursor(Qt.PointingHandCursor)
        self.btn_c_import.clicked.connect(self._open_import_dialog)

        self.btn_c_generate = QPushButton(self.tr.t("btn_gnarate"))
        self.btn_c_generate.setCursor(Qt.PointingHandCursor)
        self.btn_c_generate.clicked.connect(self._open_generate_dialog)

        self.btn_c_delete_batch = QPushButton(self.tr.t("delete_batch"))
        self.btn_c_delete_batch.setProperty("variant", "ghost")
        self.btn_c_delete_batch.setCursor(Qt.PointingHandCursor)
        self.btn_c_delete_batch.clicked.connect(self._delete_selected_batch)

        self.btn_c_clear = QPushButton(self.tr.t("btn_clear"))
        self.btn_c_clear.setProperty("variant", "danger")
        self.btn_c_clear.setCursor(Qt.PointingHandCursor)
        self.btn_c_clear.clicked.connect(self._clear_contacts)

        self.btn_c_export_ok = QPushButton(self.tr.t("export_success"))
        self.btn_c_export_ok.setCursor(Qt.PointingHandCursor)
        self.btn_c_export_ok.clicked.connect(lambda: self._export_csv("success"))

        self.btn_c_export_all = QPushButton(self.tr.t("export_all"))
        self.btn_c_export_all.setCursor(Qt.PointingHandCursor)
        self.btn_c_export_all.clicked.connect(lambda: self._export_csv("all"))

        tb_layout.addWidget(self.btn_c_import)
        tb_layout.addWidget(self.btn_c_generate)
        tb_layout.addWidget(self.btn_c_delete_batch)
        tb_layout.addWidget(self.btn_c_clear)
        tb_layout.addStretch()
        tb_layout.addWidget(self.btn_c_export_ok)
        tb_layout.addWidget(self.btn_c_export_all)
        tb_col.addLayout(tb_layout)

        batch_row = QHBoxLayout()
        batch_row.setSpacing(8)
        self.contacts_batch_combo = QComboBox()
        self.contacts_batch_combo.setMinimumWidth(260)
        self.contacts_batch_combo.currentIndexChanged.connect(self._on_contacts_batch_selected)

        self.btn_c_select_all = QPushButton(self.tr.t("select_all_visible"))
        self.btn_c_select_all.setProperty("variant", "ghost")
        self.btn_c_select_all.setCursor(Qt.PointingHandCursor)
        self.btn_c_select_all.clicked.connect(lambda: self._select_visible_contacts(self.contacts_proxy_page, "all"))

        self.btn_c_deselect_all = QPushButton(self.tr.t("deselect_all_visible"))
        self.btn_c_deselect_all.setProperty("variant", "ghost")
        self.btn_c_deselect_all.setCursor(Qt.PointingHandCursor)
        self.btn_c_deselect_all.clicked.connect(lambda: self._select_visible_contacts(self.contacts_proxy_page, "none"))

        self.btn_c_select_wa = QPushButton(self.tr.t("select_wa_available"))
        self.btn_c_select_wa.setProperty("variant", "ghost")
        self.btn_c_select_wa.setCursor(Qt.PointingHandCursor)
        self.btn_c_select_wa.clicked.connect(lambda: self._select_visible_contacts(self.contacts_proxy_page, "wa_available"))

        self.lbl_contacts_selection = QLabel("Checked: 0")
        self.lbl_contacts_selection.setObjectName("MutedLabel")

        batch_row.addWidget(self.contacts_batch_combo, 1)
        batch_row.addWidget(self.btn_c_select_all)
        batch_row.addWidget(self.btn_c_deselect_all)
        batch_row.addWidget(self.btn_c_select_wa)
        batch_row.addWidget(self.lbl_contacts_selection)
        tb_col.addLayout(batch_row)

        layout.addWidget(toolbar_card)

        table_card = QFrame()
        table_card.setProperty("card", True)
        tc_layout = QVBoxLayout(table_card)
        tc_layout.setContentsMargins(16, 14, 16, 14)
        tc_layout.setSpacing(10)

        f_row = QHBoxLayout()
        self.page_filter_chips = {}
        for key in ("all", "selected", "available", "pending", "success", "failed"):
            chip = QPushButton(self.tr.t(f"filter_{key}"))
            chip.setProperty("chip", True)
            chip.setProperty("active", key == "all")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, k=key: self._set_contacts_page_filter(k))
            self.page_filter_chips[key] = chip
            f_row.addWidget(chip)
        f_row.addStretch()
        self.page_search_input = QLineEdit()
        self.page_search_input.setPlaceholderText(self.tr.t("search_contacts_placeholder"))
        self.page_search_input.setMaximumWidth(250)
        self.page_search_input.textChanged.connect(self.contacts_proxy_page.set_search_text)
        f_row.addWidget(self.page_search_input)
        tc_layout.addLayout(f_row)

        self.table_contacts_full = QTableView()
        self.table_contacts_full.setModel(self.contacts_proxy_page)
        self.table_contacts_full.setAlternatingRowColors(True)
        self.table_contacts_full.setSelectionBehavior(QTableView.SelectRows)
        self.table_contacts_full.verticalHeader().setVisible(False)
        self.table_contacts_full.verticalHeader().setDefaultSectionSize(36)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table_contacts_full.setColumnWidth(0, 38)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table_contacts_full.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        tc_layout.addWidget(self.table_contacts_full, 1)

        layout.addWidget(table_card, 1)
        return page

    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        card = QFrame()
        card.setProperty("card", True)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(16, 14, 16, 14)
        c_layout.setSpacing(10)

        bar = QHBoxLayout()
        self.lbl_logs_title = QLabel(self.tr.t("nav_logs"))
        self.lbl_logs_title.setObjectName("SectionTitle")
        self.btn_copy_logs = QPushButton(self.tr.t("copy_logs"))
        self.btn_copy_logs.clicked.connect(self._copy_logs)
        self.btn_clear_logs = QPushButton(self.tr.t("clear_logs"))
        self.btn_clear_logs.setProperty("variant", "ghost")
        self.btn_clear_logs.clicked.connect(self._clear_logs)
        bar.addWidget(self.lbl_logs_title)
        bar.addStretch()
        bar.addWidget(self.btn_copy_logs)
        bar.addWidget(self.btn_clear_logs)

        self.full_log_box = QPlainTextEdit()
        self.full_log_box.setObjectName("LogConsole")
        self.full_log_box.setReadOnly(True)

        c_layout.addLayout(bar)
        c_layout.addWidget(self.full_log_box, 1)
        layout.addWidget(card, 1)
        return page

    def _open_external_url(self, url: str):
        QDesktopServices.openUrl(QUrl(url))

    def _build_credits_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setStyleSheet("background: transparent;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 18, 24, 24)
        layout.setSpacing(14)

        # 1. Product Banner Card
        banner_card = QFrame()
        banner_card.setProperty("card", True)
        banner_row = QHBoxLayout(banner_card)
        banner_row.setContentsMargins(20, 18, 20, 18)
        banner_row.setSpacing(16)

        logo_lbl = QLabel()
        logo_pix = render_app_logo_pixmap(144)
        logo_pix.setDevicePixelRatio(2.0)
        logo_lbl.setPixmap(logo_pix)
        logo_lbl.setFixedSize(72, 72)
        logo_lbl.setAlignment(Qt.AlignCenter)

        banner_text = QVBoxLayout()
        banner_text.setSpacing(4)
        title_line = QHBoxLayout()
        title_line.setSpacing(10)
        self.lbl_credits_app_title = QLabel(self.tr.t("app_title"))
        self.lbl_credits_app_title.setObjectName("PageTitle")
        self.lbl_credits_version = QLabel(f"v{self.VERSION}")
        self.lbl_credits_version.setObjectName("VersionPill")
        self.lbl_credits_version.setAlignment(Qt.AlignCenter)
        title_line.addWidget(self.lbl_credits_app_title)
        title_line.addWidget(self.lbl_credits_version)
        title_line.addStretch()

        self.lbl_credits_tagline = QLabel(self.tr.t("credits_app_tagline"))
        self.lbl_credits_tagline.setObjectName("MutedLabel")
        self.lbl_credits_tagline.setWordWrap(True)

        banner_text.addLayout(title_line)
        banner_text.addWidget(self.lbl_credits_tagline)

        self.btn_credits_site_top = QPushButton(self.tr.t("credits_visit_website"))
        self.btn_credits_site_top.setProperty("variant", "primary")
        self.btn_credits_site_top.setCursor(Qt.PointingHandCursor)
        self.btn_credits_site_top.clicked.connect(
            lambda: self._open_external_url("https://www.cnetinfosystem.com/")
        )

        banner_row.addWidget(logo_lbl)
        banner_row.addLayout(banner_text, 1)
        banner_row.addWidget(self.btn_credits_site_top, 0, Qt.AlignVCenter)
        layout.addWidget(banner_card)

        # 2. Company & Developer Two-Column Cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        # Left Card: Company (CNET Infosystem)
        company_card = QFrame()
        company_card.setProperty("card", True)
        comp_layout = QVBoxLayout(company_card)
        comp_layout.setContentsMargins(20, 18, 20, 18)
        comp_layout.setSpacing(10)

        self.lbl_company_badge = QLabel(self.tr.t("credits_company_badge"))
        self.lbl_company_badge.setObjectName("VersionPill")
        self.lbl_company_badge.setSizePolicy(self.lbl_company_badge.sizePolicy().horizontalPolicy(), self.lbl_company_badge.sizePolicy().verticalPolicy())
        self.lbl_company_badge.setMaximumWidth(110)
        self.lbl_company_badge.setAlignment(Qt.AlignCenter)

        lbl_company_name = QLabel("CNET Infosystem")
        lbl_company_name.setObjectName("PageTitle")

        self.lbl_company_desc = QLabel(self.tr.t("credits_company_desc"))
        self.lbl_company_desc.setObjectName("MutedLabel")
        self.lbl_company_desc.setWordWrap(True)
        self.lbl_company_desc.setStyleSheet("line-height: 1.45;")

        company_meta = QLabel(
            "Website: https://www.cnetinfosystem.com/\n"
            "Email: sales@cnetinfosystem.com\n"
            "Phone: +91-7065043632  •  +91-9811209922\n"
            "Office: Block H-69, Sector 63, Noida, UP - 201307, India"
        )
        company_meta.setWordWrap(True)
        company_meta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        company_meta.setStyleSheet("font-size: 12.5px; line-height: 1.55;")

        comp_actions = QHBoxLayout()
        comp_actions.setSpacing(8)
        btn_cnet_web = QPushButton("🌐  cnetinfosystem.com")
        btn_cnet_web.setProperty("variant", "primary")
        btn_cnet_web.setCursor(Qt.PointingHandCursor)
        btn_cnet_web.clicked.connect(lambda: self._open_external_url("https://www.cnetinfosystem.com/"))

        btn_cnet_mail = QPushButton("✉  sales@cnetinfosystem.com")
        btn_cnet_mail.setProperty("variant", "ghost")
        btn_cnet_mail.setCursor(Qt.PointingHandCursor)
        btn_cnet_mail.clicked.connect(lambda: self._open_external_url("mailto:sales@cnetinfosystem.com"))

        comp_actions.addWidget(btn_cnet_web)
        comp_actions.addWidget(btn_cnet_mail)
        comp_actions.addStretch()

        comp_layout.addWidget(self.lbl_company_badge)
        comp_layout.addWidget(lbl_company_name)
        comp_layout.addWidget(self.lbl_company_desc)
        comp_layout.addWidget(company_meta)
        comp_layout.addStretch()
        comp_layout.addLayout(comp_actions)

        # Right Card: Developer (Pratik Shourabh)
        dev_card = QFrame()
        dev_card.setProperty("card", True)
        dev_layout = QVBoxLayout(dev_card)
        dev_layout.setContentsMargins(20, 18, 20, 18)
        dev_layout.setSpacing(10)

        self.lbl_dev_badge = QLabel(self.tr.t("credits_dev_badge"))
        self.lbl_dev_badge.setObjectName("VersionPill")
        self.lbl_dev_badge.setMaximumWidth(120)
        self.lbl_dev_badge.setAlignment(Qt.AlignCenter)

        dev_title_row = QHBoxLayout()
        dev_title_row.setSpacing(8)
        lbl_dev_name = QLabel("Pratik Shourabh")
        lbl_dev_name.setObjectName("PageTitle")
        lbl_dev_handle = QLabel("@Pratik9122558849")
        lbl_dev_handle.setObjectName("MutedLabel")
        dev_title_row.addWidget(lbl_dev_name)
        dev_title_row.addWidget(lbl_dev_handle)
        dev_title_row.addStretch()

        self.lbl_dev_role = QLabel(self.tr.t("credits_dev_role"))
        self.lbl_dev_role.setObjectName("SectionTitle")
        self.lbl_dev_role.setWordWrap(True)

        self.lbl_dev_bio = QLabel(self.tr.t("credits_dev_bio"))
        self.lbl_dev_bio.setObjectName("MutedLabel")
        self.lbl_dev_bio.setWordWrap(True)
        self.lbl_dev_bio.setStyleSheet("line-height: 1.45;")

        self.lbl_dev_stack_title = QLabel(self.tr.t("credits_tech_stack"))
        self.lbl_dev_stack_title.setStyleSheet("font-weight: 700; font-size: 12px;")

        dev_meta = QLabel(
            "Location: Noida / Delhi, India  •  Phone: +91 7004339206\n"
            "Stack: PHP • Laravel • CodeIgniter • Python • PyQt5 • Selenium • MySQL • JS • REST APIs"
        )
        dev_meta.setWordWrap(True)
        dev_meta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        dev_meta.setStyleSheet("font-size: 12.5px; line-height: 1.55;")

        dev_actions = QHBoxLayout()
        dev_actions.setSpacing(8)
        btn_dev_gh = QPushButton("GitHub Profile")
        btn_dev_gh.setProperty("variant", "primary")
        btn_dev_gh.setCursor(Qt.PointingHandCursor)
        btn_dev_gh.clicked.connect(lambda: self._open_external_url("https://github.com/Pratik9122558849"))

        btn_dev_aboutme = QPushButton("about.me/pratikshourabh")
        btn_dev_aboutme.setProperty("variant", "ghost")
        btn_dev_aboutme.setCursor(Qt.PointingHandCursor)
        btn_dev_aboutme.clicked.connect(lambda: self._open_external_url("https://about.me/pratikshourabh"))

        dev_actions.addWidget(btn_dev_gh)
        dev_actions.addWidget(btn_dev_aboutme)
        dev_actions.addStretch()

        dev_layout.addWidget(self.lbl_dev_badge)
        dev_layout.addLayout(dev_title_row)
        dev_layout.addWidget(self.lbl_dev_role)
        dev_layout.addWidget(self.lbl_dev_bio)
        dev_layout.addWidget(self.lbl_dev_stack_title)
        dev_layout.addWidget(dev_meta)
        dev_layout.addStretch()
        dev_layout.addLayout(dev_actions)

        cards_row.addWidget(company_card, 1)
        cards_row.addWidget(dev_card, 1)
        layout.addLayout(cards_row)

        # 3. Verified Developer Profiles & Social Links Card
        links_card = QFrame()
        links_card.setProperty("card", True)
        links_layout = QVBoxLayout(links_card)
        links_layout.setContentsMargins(20, 16, 20, 18)
        links_layout.setSpacing(12)

        self.lbl_credits_links_title = QLabel(self.tr.t("credits_links_title"))
        self.lbl_credits_links_title.setObjectName("SectionTitle")
        links_layout.addWidget(self.lbl_credits_links_title)

        links_grid = QGridLayout()
        links_grid.setSpacing(10)

        social_links = [
            ("GitHub", "github.com/Pratik9122558849", "https://github.com/Pratik9122558849"),
            ("About.me", "about.me/pratikshourabh", "https://about.me/pratikshourabh"),
            ("YouTube", "Pratik Shourabh Channel", "https://www.youtube.com/channel/UC_alDCHE4Td03PNTlaXQWeA"),
            ("Instagram", "@pratik_shourabh", "https://www.instagram.com/pratik_shourabh/"),
            ("Facebook", "pratik.shourabh", "https://www.facebook.com/pratik.shourabh"),
            ("X (Twitter)", "@pratikshourabh", "https://x.com/pratikshourabh"),
            ("Hugging Face", "huggingface.co/pratikshourabh", "https://huggingface.co/pratikshourabh"),
            ("CNET Infosystem", "www.cnetinfosystem.com", "https://www.cnetinfosystem.com/"),
        ]

        for idx, (platform, handle, url) in enumerate(social_links):
            btn = QPushButton(f"{platform}\n{handle}")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(url)
            btn.setMinimumHeight(54)
            btn.clicked.connect(lambda _c=False, target=url: self._open_external_url(target))
            row_idx = idx // 4
            col_idx = idx % 4
            links_grid.addWidget(btn, row_idx, col_idx)

        links_layout.addLayout(links_grid)
        layout.addWidget(links_card)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    # ------------------------------------------------------------------ Navigation & Theme
    def _switch_page(self, idx: int):
        self.pages.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == idx)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._update_header_texts()

    def _toggle_theme(self):
        next_theme = "light" if self.current_theme == "dark" else "dark"
        self._apply_theme(next_theme)

    def _apply_theme(self, theme_name: str):
        self.current_theme = theme_name
        # Keep the theme stylesheet scoped to this window. Applying it to the
        # whole QApplication forces Qt to re-polish every top-level window.
        self.setStyleSheet(get_stylesheet(theme_name))
        self.donut_chart.set_theme(theme_name)
        self.contacts_model.set_theme(theme_name)
        self.campaign_history_model.set_theme(theme_name)
        # Theme changes affect model-provided foreground colors. Repaint only
        # the visible table regions instead of emitting dataChanged for every
        # saved contact and campaign row.
        for table in (
            self.table_campaign,
            self.table_contacts_full,
            self.table_campaign_history,
        ):
            table.viewport().update()
        self.btn_theme.setText(
            ("☀️  " + self.tr.t("theme_light")) if theme_name == "dark" else ("🌙  " + self.tr.t("theme_dark"))
        )

    def _on_lang_changed(self):
        code = self.lang_combo.currentData()
        if code:
            self.tr.set_lang(code)
            self._apply_translations()

    def _update_header_texts(self):
        idx = self.pages.currentIndex()
        if idx == 0:
            self.lbl_page_title.setText(self.tr.t("nav_dashboard"))
            self.lbl_page_sub.setText(self.tr.t("header_campaigns_sub"))
        elif idx == 1:
            self.lbl_page_title.setText(self.tr.t("nav_campaigns"))
            self.lbl_page_sub.setText(self.tr.t("header_campaign_history_sub"))
        elif idx == 2:
            self.lbl_page_title.setText(self.tr.t("nav_contacts"))
            self.lbl_page_sub.setText(self.tr.t("header_contacts_sub"))
        elif idx == 3:
            self.lbl_page_title.setText(self.tr.t("nav_logs"))
            self.lbl_page_sub.setText(self.tr.t("header_logs_sub"))
        else:
            self.lbl_page_title.setText(self.tr.t("nav_credits"))
            self.lbl_page_sub.setText(self.tr.t("header_credits_sub"))

    def _apply_translations(self):
        self.setWindowTitle(f"{self.tr.t('app_title')}  v{self.VERSION}")
        self.lbl_brand.setText(self.tr.t("brand_name"))
        self.lbl_brand_sub.setText(self.tr.t("brand_sub"))
        self.btn_nav_dashboard.setText("  " + self.tr.t("nav_dashboard"))
        self.btn_nav_campaigns.setText("  " + self.tr.t("nav_campaigns"))
        self.btn_nav_contacts.setText("  " + self.tr.t("nav_contacts"))
        self.btn_nav_logs.setText("  " + self.tr.t("nav_logs"))
        self.btn_nav_credits.setText("  " + self.tr.t("nav_credits"))
        self.lbl_area_code.setText(self.tr.t("country_code"))
        self.btn_sessions.setText(self.tr.t("btn_acclist"))
        self.btn_theme.setText(
            ("☀️  " + self.tr.t("theme_light")) if self.current_theme == "dark" else ("🌙  " + self.tr.t("theme_dark"))
        )

        self.btn_hdr_import.setText(self.tr.t("btn_import"))
        self.btn_hdr_generate.setText(self.tr.t("btn_gnarate"))
        self.btn_hdr_export.setText(self.tr.t("btn_export"))
        self.act_export_all.setText(self.tr.t("export_all"))
        self.act_export_ok.setText(self.tr.t("export_success"))
        self.act_export_fail.setText(self.tr.t("export_failed"))

        self.card_total.set_labels(self.tr.t("label_count_txt"), self.tr.t("stat_total_sub"))
        self.card_reviewed.set_labels(self.tr.t("label_count_txt_3"), self.tr.t("stat_reviewed_sub"))
        self.card_success.set_labels(self.tr.t("label_count_txt_4"), self.tr.t("stat_success_sub"))
        self.card_failed.set_labels(self.tr.t("label_count_txt_5"), self.tr.t("stat_failed_sub"))

        self.lbl_progress_title.setText(self.tr.t("progress_title"))
        self.btn_start.setText("▶  " + self.tr.t("btn_start"))
        self.btn_pause.setText(("▶  " + self.tr.t("resume")) if self._is_paused else ("⏸  " + self.tr.t("pause")))
        self.btn_stop.setText("■  " + self.tr.t("btn_stop"))

        self.mode_tabs.setTabText(0, self.tr.t("start_tab_a"))
        self.mode_tabs.setTabText(1, self.tr.t("start_tab_m"))
        self.mode_tabs.setTabText(2, self.tr.t("start_tab_i"))
        self.lbl_check_desc.setText(self.tr.t("textBrowser"))
        self.lbl_msg_body.setText(self.tr.t("label"))
        self.msg_editor.setPlaceholderText(self.tr.t("textMSG"))
        self.lbl_delay_m.setText(self.tr.t("label_2"))
        self.lbl_and_m.setText(self.tr.t("label_3"))
        self.lbl_sec_m.setText(self.tr.t("delay_sec"))
        self.lbl_caption.setText(self.tr.t("label_caption"))
        self.caption_editor.setPlaceholderText(self.tr.t("caption_ttp"))
        self.btn_pick_img.setText(self.tr.t("btn_img"))
        if not self.selected_image_path:
            self.lbl_img_name.setText(self.tr.t("no_image_selected"))
        self.lbl_delay_i.setText(self.tr.t("label_11"))
        self.lbl_and_i.setText(self.tr.t("label_10"))
        self.lbl_sec_i.setText(self.tr.t("delay_sec"))
        self.chk_remember.setText(self.tr.t("remember_session"))

        for key, chip in self.filter_chips.items():
            chip.setText(self.tr.t(f"filter_{key}"))
        for key, chip in self.page_filter_chips.items():
            chip.setText(self.tr.t(f"filter_{key}"))
        self.search_input.setPlaceholderText(self.tr.t("search_contacts_placeholder"))
        self.page_search_input.setPlaceholderText(self.tr.t("search_contacts_placeholder"))

        self.btn_dash_select_all.setText(self.tr.t("select_all_visible"))
        self.btn_dash_deselect_all.setText(self.tr.t("deselect_all_visible"))
        self.btn_dash_select_wa.setText(self.tr.t("select_wa_available"))
        self.btn_c_select_all.setText(self.tr.t("select_all_visible"))
        self.btn_c_deselect_all.setText(self.tr.t("deselect_all_visible"))
        self.btn_c_select_wa.setText(self.tr.t("select_wa_available"))
        self.btn_c_delete_batch.setText(self.tr.t("delete_batch"))

        self.contacts_model.set_headers([
            self.tr.t("col_select"),
            self.tr.t("tb_header_tel"),
            self.tr.t("col_name"),
            self.tr.t("col_batch"),
            self.tr.t("col_whatsapp"),
            self.tr.t("col_status"),
        ])
        self.contacts_model.set_wa_labels(
            self.tr.t("wa_available"),
            self.tr.t("wa_not_available"),
            self.tr.t("wa_unknown"),
        )
        self._refresh_batch_combos()

        self.camp_search_input.setPlaceholderText(self.tr.t("camp_search_placeholder"))
        self.btn_camp_export.setText(self.tr.t("camp_export_csv"))
        self.btn_camp_clear.setText(self.tr.t("camp_clear_history"))
        for key, chip in self.camp_filter_chips.items():
            chip.setText(self.tr.t(f"camp_filter_{key}"))
        self.campaign_history_model.set_headers([
            self.tr.t("camp_col_time"),
            self.tr.t("camp_col_number"),
            self.tr.t("camp_col_message"),
            self.tr.t("camp_col_image"),
            self.tr.t("camp_col_status"),
        ])
        self.lbl_camp_detail_title.setText(self.tr.t("camp_detail_title"))
        self._refresh_campaign_run_combo()

        self.btn_c_import.setText(self.tr.t("btn_import"))
        self.btn_c_generate.setText(self.tr.t("btn_gnarate"))
        self.btn_c_clear.setText(self.tr.t("btn_clear"))
        self.btn_c_export_ok.setText(self.tr.t("export_success"))
        self.btn_c_export_all.setText(self.tr.t("export_all"))

        self.lbl_logs_title.setText(self.tr.t("nav_logs"))
        self.btn_copy_logs.setText(self.tr.t("copy_logs"))
        self.btn_clear_logs.setText(self.tr.t("clear_logs"))

        self.lbl_credits_app_title.setText(self.tr.t("app_title"))
        self.lbl_credits_tagline.setText(self.tr.t("credits_app_tagline"))
        self.btn_credits_site_top.setText(self.tr.t("credits_visit_website"))
        self.lbl_company_badge.setText(self.tr.t("credits_company_badge"))
        self.lbl_company_desc.setText(self.tr.t("credits_company_desc"))
        self.lbl_dev_badge.setText(self.tr.t("credits_dev_badge"))
        self.lbl_dev_role.setText(self.tr.t("credits_dev_role"))
        self.lbl_dev_bio.setText(self.tr.t("credits_dev_bio"))
        self.lbl_dev_stack_title.setText(self.tr.t("credits_tech_stack"))
        self.lbl_credits_links_title.setText(self.tr.t("credits_links_title"))

        self._update_char_count()
        self._update_header_texts()
        self.status_pill.set_state(self._current_status_key, self.tr.t(f"status_{self._current_status_key}"))

    # ------------------------------------------------------------------ Campaign History
    def _refresh_campaign_run_combo(self):
        current_id = self.camp_run_combo.currentData()
        self.camp_run_combo.blockSignals(True)
        self.camp_run_combo.clear()
        self.camp_run_combo.addItem(self.tr.t("camp_all_runs"), 0)
        for c in self.history_store.list_campaigns():
            label = (
                f"#{c['id']}  •  {c['created_at']}  •  {c['mode']} "
                f"({c['success_count']}/{c['total_count']})"
            )
            self.camp_run_combo.addItem(label, c["id"])
        if current_id is not None:
            idx = self.camp_run_combo.findData(current_id)
            if idx >= 0:
                self.camp_run_combo.setCurrentIndex(idx)
        self.camp_run_combo.blockSignals(False)

    def _reload_campaign_history(self):
        self._refresh_campaign_run_combo()
        camp_id = self.camp_run_combo.currentData() or 0
        rows = self.history_store.fetch_messages(camp_id if camp_id > 0 else None)
        self.campaign_history_model.set_messages(rows)
        self._refresh_campaign_history_stats()
        if rows:
            self.table_campaign_history.selectRow(0)
        else:
            self._clear_campaign_detail_pane()

    def _on_campaign_run_selected(self):
        camp_id = self.camp_run_combo.currentData() or 0
        rows = self.history_store.fetch_messages(camp_id if camp_id > 0 else None)
        self.campaign_history_model.set_messages(rows)
        self._refresh_campaign_history_stats()
        if rows:
            self.table_campaign_history.selectRow(0)
        else:
            self._clear_campaign_detail_pane()

    def _set_campaign_history_filter(self, key: str):
        self.campaign_history_proxy.set_status_filter(key)
        for k, chip in self.camp_filter_chips.items():
            chip.setProperty("active", k == key)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _refresh_campaign_history_stats(self):
        total, dbl, sgl, sent, err = self.campaign_history_model.counts()
        self.lbl_camp_stats.setText(
            f"Total: {total}  •  ✓✓ Double Tick: {dbl}  •  ✓ Single Tick: {sgl}  •  ● Sent: {sent}  •  ✕ Error: {err}"
        )

    def _clear_campaign_detail_pane(self):
        self.lbl_camp_detail_meta.setText(self.tr.t("camp_detail_empty"))
        self.camp_detail_text.setPlainText("")
        self.camp_detail_img.setPixmap(QPixmap())
        self.camp_detail_img.setText("No Image")
        self.lbl_camp_detail_img_name.setText("")

    def _on_campaign_history_row_selected(self, current, _previous=None):
        if not current.isValid():
            self._clear_campaign_detail_pane()
            return
        src_idx = self.campaign_history_proxy.mapToSource(current)
        row = self.campaign_history_model.get_row(src_idx.row())
        if not row:
            self._clear_campaign_detail_pane()
            return

        status_key = row.get("status", "sent")
        status_label = self.campaign_history_model.STATUS_LABELS.get(status_key, status_key)
        detail = row.get("detail") or ""
        meta = (
            f"Time: {row.get('sent_at', '')}   •   "
            f"Number: {row.get('number', '')}   •   "
            f"Mode: {row.get('mode', '')}   •   "
            f"Status: {status_label}"
        )
        if detail:
            meta += f"\nNote: {detail}"
        self.lbl_camp_detail_meta.setText(meta)

        msg = row.get("message_text") or ""
        self.camp_detail_text.setPlainText(msg if msg else "(No text / caption)")

        img_path = (row.get("image_path") or "").strip()
        if img_path and os.path.isfile(img_path):
            pix = QPixmap(img_path)
            if not pix.isNull():
                self.camp_detail_img.setPixmap(
                    pix.scaled(140, 102, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            else:
                self.camp_detail_img.setPixmap(QPixmap())
                self.camp_detail_img.setText(os.path.splitext(img_path)[1].upper() or "MEDIA")
            self.lbl_camp_detail_img_name.setText(os.path.basename(img_path))
        elif img_path:
            self.camp_detail_img.setPixmap(QPixmap())
            self.camp_detail_img.setText("File Missing")
            self.lbl_camp_detail_img_name.setText(os.path.basename(img_path))
        else:
            self.camp_detail_img.setPixmap(QPixmap())
            self.camp_detail_img.setText("No Image")
            self.lbl_camp_detail_img_name.setText("")

    def _export_campaign_history_csv(self):
        proxy_count = self.campaign_history_proxy.rowCount()
        if proxy_count == 0:
            show_alert(self, self.tr.t("camp_export_csv"), self.tr.t("export_err"), "warning")
            return

        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        default_dir = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_path = os.path.join(default_dir, f"whatsapp_campaign_history_{stamp}.csv")

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("camp_export_csv"),
            default_path,
            "CSV Files (*.csv)",
        )
        if not out_path:
            return
        try:
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Time", "Number", "Mode", "Message", "Image", "Status", "Detail"])
                for r in range(proxy_count):
                    src = self.campaign_history_proxy.mapToSource(self.campaign_history_proxy.index(r, 0))
                    row = self.campaign_history_model.get_row(src.row())
                    writer.writerow([
                        row.get("sent_at", ""),
                        row.get("number", ""),
                        row.get("mode", ""),
                        row.get("message_text", ""),
                        row.get("image_path", ""),
                        row.get("status", ""),
                        row.get("detail", ""),
                    ])
            show_alert(
                self,
                self.tr.t("camp_export_csv"),
                f"{self.tr.t('export_sucs')}\n\n{out_path}",
                "info",
            )
        except Exception as exc:
            show_alert(self, self.tr.t("camp_export_csv"), str(exc), "error")

    def _clear_campaign_history(self):
        if not self.history_store.fetch_messages():
            return
        box = QMessageBox(self)
        box.setWindowIcon(build_app_icon())
        box.setWindowTitle(self.tr.t("camp_clear_history"))
        box.setText(self.tr.t("camp_confirm_clear"))
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        if box.exec_() == QMessageBox.Yes:
            self.history_store.clear_history()
            self._reload_campaign_history()

    def _on_worker_message_logged(self, payload: dict):
        if self._active_campaign_id is None:
            mode_label = payload.get("mode") or "Text"
            self._active_campaign_id = self.history_store.create_campaign(
                mode_label,
                payload.get("message_text", ""),
                payload.get("image_path", ""),
                self._campaign_total,
            )
        self.history_store.add_message(
            campaign_id=self._active_campaign_id,
            sent_at=payload.get("sent_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            number=payload.get("number", ""),
            mode=payload.get("mode", "Text"),
            message_text=payload.get("message_text", ""),
            image_path=payload.get("image_path", ""),
            status=payload.get("status", "sent"),
            detail=payload.get("detail", ""),
        )
        self.history_store.update_campaign_counts(
            self._active_campaign_id,
            self._campaign_success,
            self._campaign_failed,
        )
        self._refresh_campaign_run_combo()
        selected_camp = self.camp_run_combo.currentData() or 0
        if selected_camp in (0, self._active_campaign_id):
            row_copy = dict(payload)
            row_copy["campaign_id"] = self._active_campaign_id
            self.campaign_history_model.prepend_message(row_copy)
            self._refresh_campaign_history_stats()
            if self.table_campaign_history.currentIndex().row() < 0:
                self.table_campaign_history.selectRow(0)

    # ------------------------------------------------------------------ Contacts & Filters
    def _set_status_filter(self, key: str):
        self.proxy_model.set_status_filter(key)
        for k, chip in self.filter_chips.items():
            chip.setProperty("active", k == key)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _set_contacts_page_filter(self, key: str):
        self.contacts_proxy_page.set_status_filter(key)
        for k, chip in self.page_filter_chips.items():
            chip.setProperty("active", k == key)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _refresh_batch_combos(self, selected_batch_id: Optional[int] = None):
        if not hasattr(self, "dash_batch_combo") or not hasattr(self, "contacts_batch_combo"):
            return
        target_id = (
            selected_batch_id
            if selected_batch_id is not None
            else (self.dash_batch_combo.currentData() or 0)
        )
        batches = self.store.list_batches()
        total_contacts = sum(int(b.get("total_count") or 0) for b in batches)
        total_avail = sum(int(b.get("available_count") or 0) for b in batches)

        for combo in (self.dash_batch_combo, self.contacts_batch_combo):
            combo.blockSignals(True)
            combo.clear()
            all_label = f"{self.tr.t('all_batches')} ({total_contacts} • WA: {total_avail})"
            combo.addItem(all_label, 0)
            for b in batches:
                b_cnt = int(b.get("total_count") or 0)
                b_wa = int(b.get("available_count") or 0)
                b_sel = int(b.get("selected_count") or 0)
                combo.addItem(
                    f"{b['name']}  ({b_sel}/{b_cnt} ✓ • WA: {b_wa})",
                    int(b["id"]),
                )
            idx = combo.findData(int(target_id or 0))
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)

        active_id = int(self.contacts_batch_combo.currentData() or 0)
        self.proxy_model.set_batch_filter(active_id)
        self.contacts_proxy_page.set_batch_filter(active_id)
        if hasattr(self, "btn_c_delete_batch"):
            self.btn_c_delete_batch.setEnabled((not self._is_running) and active_id > 0)

    def _sync_batch_selection(self, batch_id: int):
        batch_id = int(batch_id or 0)
        for combo in (self.dash_batch_combo, self.contacts_batch_combo):
            combo.blockSignals(True)
            idx = combo.findData(batch_id)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)
        self.proxy_model.set_batch_filter(batch_id)
        self.contacts_proxy_page.set_batch_filter(batch_id)
        if hasattr(self, "btn_c_delete_batch"):
            self.btn_c_delete_batch.setEnabled((not self._is_running) and batch_id > 0)
        self._refresh_selection_labels()

    def _on_dash_batch_selected(self):
        batch_id = self.dash_batch_combo.currentData() or 0
        self._sync_batch_selection(batch_id)

    def _on_contacts_batch_selected(self):
        batch_id = self.contacts_batch_combo.currentData() or 0
        self._sync_batch_selection(batch_id)

    def _reload_saved_contacts(self, select_batch_id: Optional[int] = None):
        rows = self.store.fetch_contacts()
        self.contacts_model.load_contacts(rows)
        self._refresh_batch_combos(select_batch_id)
        self._refresh_stats_ui()
        if rows:
            self._append_log(f"Loaded {len(rows)} saved contacts from local database.")

    def _on_contact_selection_toggled(self, contact_id: int, checked: bool):
        self.store.set_contact_selected(contact_id, checked)
        self._refresh_batch_combos()
        self._refresh_selection_labels()

    def _select_visible_contacts(self, proxy: ContactsFilterProxyModel, mode: str):
        row_count = proxy.rowCount()
        if row_count == 0:
            return
        to_check: List[int] = []
        to_uncheck: List[int] = []
        for r in range(row_count):
            src_row = proxy.mapToSource(proxy.index(r, 0)).row()
            row_data = self.contacts_model.row_at(src_row)
            if not row_data:
                continue
            if mode == "all":
                to_check.append(src_row)
            elif mode == "none":
                to_uncheck.append(src_row)
            elif mode == "wa_available":
                if row_data.get("wa_status") == "available":
                    to_check.append(src_row)
                else:
                    to_uncheck.append(src_row)
        if to_check:
            ids = self.contacts_model.set_rows_selected(to_check, True)
            self.store.set_contacts_selected(ids, True)
        if to_uncheck:
            ids = self.contacts_model.set_rows_selected(to_uncheck, False)
            self.store.set_contacts_selected(ids, False)
        self._refresh_batch_combos()
        self._refresh_selection_labels()

    def _delete_selected_batch(self):
        batch_id = int(self.contacts_batch_combo.currentData() or 0)
        if batch_id <= 0:
            return
        box = QMessageBox(self)
        box.setWindowIcon(build_app_icon())
        box.setWindowTitle(self.tr.t("delete_batch"))
        box.setText(self.tr.t("confirm_delete_batch"))
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        if box.exec_() == QMessageBox.Yes:
            self.store.delete_batch(batch_id)
            self._reload_saved_contacts(select_batch_id=0)
            self._append_log("Deleted selected contact batch.")

    def _refresh_selection_labels(self):
        if not hasattr(self, "lbl_dash_selection"):
            return
        dash_batch = int(self.dash_batch_combo.currentData() or 0)
        rows = self.contacts_model.get_all_rows()
        if dash_batch > 0:
            scoped = [r for r in rows if int(r.get("batch_id", 0)) == dash_batch]
        else:
            scoped = rows
        checked_cnt = sum(1 for r in scoped if r.get("selected"))
        wa_cnt = sum(1 for r in scoped if r.get("wa_status") == "available")
        txt = f"Checked: {checked_cnt}/{len(scoped)}  •  WA: {wa_cnt}"
        self.lbl_dash_selection.setText(txt)
        if hasattr(self, "lbl_contacts_selection"):
            self.lbl_contacts_selection.setText(txt)

    def _load_contacts_into_workspace(self, batch_name: str, contacts, source: str = "import"):
        batch_id = self.store.add_batch(batch_name, contacts, source=source)
        self._reload_saved_contacts(select_batch_id=batch_id)
        self._campaign_total = len(contacts)
        self._campaign_processed = 0
        self._campaign_success = 0
        self._campaign_failed = 0
        self._active_elapsed_sec = 0.0
        self._refresh_stats_ui()
        self._append_log(f"Saved batch '{batch_name}' with {len(contacts)} unique contacts.")

    def _load_numbers_into_workspace(self, numbers: List[str]):
        self._load_contacts_into_workspace("", numbers, source="list")

    def _open_import_dialog(self):
        dlg = ImportNumbersDialog(self.tr, self.area_code_input.text(), self)
        if dlg.exec_() == ImportNumbersDialog.Accepted and dlg.loaded_contacts:
            self._load_contacts_into_workspace(
                dlg.batch_name, dlg.loaded_contacts, source=dlg.import_source
            )
            show_alert(self, self.tr.t("btn_import"), self.tr.t("load_sucs"), "info")

    def _open_generate_dialog(self):
        dlg = GenerateNumbersDialog(self.tr, self.area_code_input.text(), self)
        if dlg.exec_() == GenerateNumbersDialog.Accepted and dlg.generated_numbers:
            self._load_contacts_into_workspace(
                dlg.batch_name, dlg.generated_numbers, source="generated"
            )
            show_alert(self, self.tr.t("btn_gnarate"), self.tr.t("listcreate_sucs"), "info")

    def _open_accounts_dialog(self):
        dlg = AccountsDialog(self.tr, parent=self)
        dlg.exec_()

    def _clear_contacts(self):
        if self.contacts_model.rowCount() == 0:
            return
        box = QMessageBox(self)
        box.setWindowIcon(build_app_icon())
        box.setWindowTitle(self.tr.t("btn_clear"))
        box.setText(self.tr.t("confirm_clear"))
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        reply = box.exec_()
        if reply == QMessageBox.Yes:
            self.store.clear()
            self.contacts_model.clear()
            self._refresh_batch_combos(0)
            self._campaign_total = 0
            self._campaign_processed = 0
            self._campaign_success = 0
            self._campaign_failed = 0
            self._active_elapsed_sec = 0.0
            self._refresh_stats_ui()
            self._append_log("Contacts list cleared.")

    def _export_csv(self, mode: str = "all"):
        rows = self.contacts_model.get_all_rows()
        if mode == "success":
            filtered = [r for r in rows if r["res"] == "success"]
        elif mode == "failed":
            filtered = [r for r in rows if r["res"] == "failed"]
        else:
            filtered = rows

        if not filtered:
            show_alert(self, self.tr.t("btn_export"), self.tr.t("export_err"), "warning")
            return

        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        default_dir = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_path = os.path.join(default_dir, f"whatsapp_{mode}_{stamp}.csv")

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("btn_export"),
            default_path,
            "CSV Files (*.csv)",
        )
        if not out_path:
            return
        try:
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Number", "Name", "Batch", "WhatsApp", "Action", "Result", "Selected"])
                for r in filtered:
                    writer.writerow([
                        r.get("num", ""),
                        r.get("name", ""),
                        r.get("batch_name", ""),
                        r.get("wa_status", "unknown"),
                        r.get("status", ""),
                        r.get("res", ""),
                        "Yes" if r.get("selected") else "No",
                    ])
            show_alert(self, self.tr.t("btn_export"), f"{self.tr.t('export_sucs')}\n\n{out_path}", "info")
        except Exception as exc:
            show_alert(self, self.tr.t("btn_export"), str(exc), "error")

    def _on_pick_image(self):
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        start_dir = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("btn_img"),
            start_dir,
            "Media Files (*.jpg *.jpeg *.png *.mp4);;All Files (*)",
        )
        if not path:
            return
        self.selected_image_path = path
        self.lbl_img_name.setText(os.path.basename(path))
        pix = QPixmap(path)
        if not pix.isNull():
            self.img_preview.setPixmap(pix.scaled(70, 70, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.img_preview.setText(os.path.splitext(path)[1].upper())

    def _update_char_count(self):
        count = len(self.msg_editor.toPlainText())
        self.lbl_char_count.setText(f"{count} {self.tr.t('chars_count')}")

    # ------------------------------------------------------------------ Campaign Execution & Analytics
    def _parse_delays(self, min_edit: QLineEdit, max_edit: QLineEdit):
        s_min = int(min_edit.text().strip() or "3")
        s_max = int(max_edit.text().strip() or "6")
        if s_max < s_min:
            s_max = s_min
        return s_min, s_max

    def _on_start_campaign(self):
        if self.contacts_model.rowCount() == 0:
            show_alert(self, self.tr.t("btn_start"), self.tr.t("ldlist_err"), "warning")
            return

        active_batch_id = int(self.dash_batch_combo.currentData() or 0)
        selected_contacts = self.contacts_model.get_selected_contacts(
            batch_id=active_batch_id if active_batch_id > 0 else None
        )
        # A number check is complete once WhatsApp availability is known. Keep
        # selected contacts available for later messaging, but don't re-check them.
        tab_idx = self.mode_tabs.currentIndex()
        if tab_idx == 0:
            selected_contacts = [
                c for c in selected_contacts
                if c.get("wa_status", "unknown") not in ("available", "not_available")
            ]
        targets = [c["num"] for c in selected_contacts]
        if not targets:
            show_alert(self, self.tr.t("btn_start"), self.tr.t("no_selected_contacts"), "warning")
            return

        remember = self.chk_remember.isChecked()

        if tab_idx == 0:
            step = "A"
            s_min, s_max = 3, 6
            text = ""
            img_path = ""
        elif tab_idx == 1:
            step = "M"
            text = self.msg_editor.toPlainText()
            if not text.strip():
                show_alert(self, self.tr.t("btn_start"), self.tr.t("inputxt_err"), "warning")
                return
            for num in targets:
                self.contacts_model.update_contact(num, "Queued", "pending")
            s_min, s_max = self._parse_delays(self.sleep_min_msg, self.sleep_max_msg)
            img_path = ""
        else:
            step = "I"
            if not self.selected_image_path:
                show_alert(self, self.tr.t("btn_start"), self.tr.t("inputimg_err"), "warning")
                return
            text = self.caption_editor.toPlainText()
            for num in targets:
                self.contacts_model.update_contact(num, "Queued", "pending")
            s_min, s_max = self._parse_delays(self.sleep_min_img, self.sleep_max_img)
            img_path = self.selected_image_path

        self._campaign_total = len(targets)
        self._campaign_processed = 0
        self._campaign_success = 0
        self._campaign_failed = 0
        self._active_elapsed_sec = 0.0
        self._last_tick_ts = time.time()
        self._is_running = True
        self._is_paused = False

        if step in ("M", "I"):
            mode_label = "Text" if step == "M" else "Image"
            self._active_campaign_id = self.history_store.create_campaign(
                mode_label, text, img_path, len(targets)
            )
            self._refresh_campaign_run_combo()
        else:
            self._active_campaign_id = None

        self._set_controls_running(True)
        self._on_status_changed("initializing")
        self._refresh_stats_ui()
        self._elapsed_timer.start()

        self._append_log(f"Starting campaign ({step}) for {len(targets)} selected contacts...")

        try:
            self.worker = Web(
                counter_start=0,
                step=step,
                numList=targets,
                sleepMin=s_min,
                sleepMax=s_max,
                text=text,
                path=img_path,
                Remember=remember,
            )
        except Exception as exc:
            log.exception("Could not initialize browser worker")
            self._on_campaign_finished("-- Browser could not be initialized --")
            self._show_browser_error(str(exc))
            return
        self.worker.lcdNumber_reviewed.connect(self._on_reviewed_updated)
        self.worker.lcdNumber_wa.connect(self._on_success_updated)
        self.worker.lcdNumber_nwa.connect(self._on_failed_updated)
        self.worker.wa.connect(self._on_contact_success)
        self.worker.nwa.connect(self._on_contact_failed)
        self.worker.contact_info.connect(self._on_worker_contact_info)
        self.worker.message_logged.connect(self._on_worker_message_logged)
        self.worker.LogBox.connect(self._append_log)
        self.worker.status_changed.connect(self._on_status_changed)
        self.worker.paused_changed.connect(self._on_paused_changed)
        self.worker.EndWork.connect(self._on_campaign_finished)
        self.worker.error_occurred.connect(self._show_browser_error)
        self.worker.start()

    def _show_browser_error(self, details: str):
        log.error("Browser startup/task error: %s", details)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("Browser Error")
        box.setText("The browser could not start or the task encountered an error.")
        box.setInformativeText(
            "Check that Google Chrome is installed and up to date. "
            f"The full error is saved in:\n{os.path.join(get_logs_dir(), 'app.log')}"
        )
        box.setDetailedText(details)
        box.exec_()

    def _on_pause_resume(self):
        if self.worker and self._is_running:
            self.worker.toggle_pause()

    def _on_stop_campaign(self):
        if self.worker and self._is_running:
            self._append_log("-- Stop requested by user --")
            self.worker.stop()
        self._is_running = False
        self._is_paused = False
        self._elapsed_timer.stop()
        self._set_controls_running(False)
        self._on_status_changed("stopped")

    def _set_controls_running(self, running: bool):
        self.btn_start.setEnabled(not running)
        self.btn_pause.setEnabled(running)
        self.btn_stop.setEnabled(running)
        self.mode_tabs.setEnabled(not running)
        self.btn_hdr_import.setEnabled(not running)
        self.btn_hdr_generate.setEnabled(not running)
        self.btn_c_import.setEnabled(not running)
        self.btn_c_generate.setEnabled(not running)
        self.btn_c_clear.setEnabled(not running)
        self.dash_batch_combo.setEnabled(not running)
        self.contacts_batch_combo.setEnabled(not running)
        self.btn_dash_select_all.setEnabled(not running)
        self.btn_dash_deselect_all.setEnabled(not running)
        self.btn_dash_select_wa.setEnabled(not running)
        self.btn_c_select_all.setEnabled(not running)
        self.btn_c_deselect_all.setEnabled(not running)
        self.btn_c_select_wa.setEnabled(not running)
        active_batch = int(self.contacts_batch_combo.currentData() or 0)
        self.btn_c_delete_batch.setEnabled((not running) and active_batch > 0)
        if not running:
            self.btn_pause.setText("⏸  " + self.tr.t("pause"))

    def _on_status_changed(self, state: str):
        self._current_status_key = state
        self.status_pill.set_state(state, self.tr.t(f"status_{state}"))
        if state == "running":
            self._last_tick_ts = time.time()

    def _on_paused_changed(self, paused: bool):
        self._is_paused = paused
        if paused:
            self.btn_pause.setText("▶  " + self.tr.t("resume"))
        else:
            self._last_tick_ts = time.time()
            self.btn_pause.setText("⏸  " + self.tr.t("pause"))

    def _on_timer_tick(self):
        now = time.time()
        if self._is_running and not self._is_paused and self._current_status_key == "running":
            if self._last_tick_ts is not None:
                self._active_elapsed_sec += now - self._last_tick_ts
        self._last_tick_ts = now
        self._refresh_progress_strip()

    def _on_reviewed_updated(self, count: int):
        self._campaign_processed = count
        self._refresh_stats_ui()

    def _on_success_updated(self, count: int):
        self._campaign_success = count
        self._refresh_stats_ui()

    def _on_failed_updated(self, count: int):
        self._campaign_failed = count
        self._refresh_stats_ui()

    def _on_worker_contact_info(self, number: str, wa_status: str, fetched_name: str):
        self.contacts_model.update_contact_info(number, wa_status, fetched_name)
        self.store.update_contact_info(number, wa_status, fetched_name)
        self._refresh_batch_combos()
        self._refresh_selection_labels()

    def _on_contact_success(self, number: str):
        mode = self.mode_tabs.currentIndex()
        label = "Checked" if mode == 0 else ("Text Sent" if mode == 1 else "Media Sent")
        self.contacts_model.update_contact(number, label, "success")
        self.store.update_status(number, label, "success")

    def _on_contact_failed(self, number: str):
        mode = self.mode_tabs.currentIndex()
        label = "Not Found" if mode == 0 else "Failed"
        self.contacts_model.update_contact(number, label, "failed")
        self.store.update_status(number, label, "failed")

    def _on_campaign_finished(self, msg: str):
        self._append_log(msg)
        self._is_running = False
        self._is_paused = False
        self._elapsed_timer.stop()
        self._set_controls_running(False)
        if self._current_status_key != "stopped":
            self._on_status_changed("completed")
        if self._active_campaign_id is not None:
            self.history_store.update_campaign_counts(
                self._active_campaign_id, self._campaign_success, self._campaign_failed
            )
            self._refresh_campaign_run_combo()
        self._refresh_stats_ui()

    def _refresh_stats_ui(self):
        total, ok_cnt, fail_cnt, _ = self.contacts_model.counts()
        reviewed = ok_cnt + fail_cnt
        self.card_total.set_value(total)
        self.card_reviewed.set_value(reviewed)
        self.card_success.set_value(ok_cnt)
        self.card_failed.set_value(fail_cnt)
        self.donut_chart.set_counts(total, ok_cnt, fail_cnt)
        self._refresh_selection_labels()

        if self._campaign_total > 0:
            self.progress_bar.setRange(0, self._campaign_total)
            self.progress_bar.setValue(min(self._campaign_total, self._campaign_processed))
        else:
            self.progress_bar.setRange(0, 1)
            self.progress_bar.setValue(0)
        self._refresh_progress_strip()

    def _refresh_progress_strip(self):
        elapsed_str = _format_duration(self._active_elapsed_sec)
        processed = self._campaign_processed
        total = self._campaign_total
        if processed > 0 and self._active_elapsed_sec > 0.5:
            rate_per_sec = processed / self._active_elapsed_sec
            speed_per_min = rate_per_sec * 60.0
            remaining = max(0, total - processed)
            eta_str = _format_duration(remaining / rate_per_sec) if remaining > 0 else "00:00"
        else:
            speed_per_min = 0.0
            eta_str = "--:--"

        self.lbl_progress_metrics.setText(
            f"{processed} / {total}   •   "
            f"{self.tr.t('elapsed_label')}: {elapsed_str}   •   "
            f"{self.tr.t('eta_label')}: {eta_str}   •   "
            f"{self.tr.t('speed_label')}: {speed_per_min:.1f} /min"
        )

    # ------------------------------------------------------------------ Logs
    def _append_log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        log.info(msg)
        self.mini_log_box.appendPlainText(line)
        self.full_log_box.appendPlainText(line)

    def _copy_logs(self):
        QApplication.clipboard().setText(self.full_log_box.toPlainText())

    def _clear_logs(self):
        self.mini_log_box.clear()
        self.full_log_box.clear()

    def closeEvent(self, event):
        if self.worker and self._is_running:
            self.worker.stop()
        self._elapsed_timer.stop()
        event.accept()
