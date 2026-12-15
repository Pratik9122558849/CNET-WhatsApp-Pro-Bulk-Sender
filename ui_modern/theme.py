import os
import sys
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


THEMES = {
    "dark": {
        "name": "dark",
        "bg_app": "#0B1120",
        "bg_sidebar": "#0F172A",
        "bg_card": "#111827",
        "bg_elevated": "#1E293B",
        "bg_input": "#1E293B",
        "bg_hover": "#263349",
        "border": "#263248",
        "border_strong": "#334155",
        "text_primary": "#F8FAFC",
        "text_secondary": "#94A3B8",
        "text_muted": "#64748B",
        "accent": "#10B981",
        "accent_hover": "#059669",
        "accent_soft": "rgba(16, 185, 129, 0.14)",
        "accent_text": "#34D399",
        "danger": "#EF4444",
        "danger_hover": "#DC2626",
        "danger_soft": "rgba(239, 68, 68, 0.14)",
        "warning": "#F59E0B",
        "warning_hover": "#D97706",
        "warning_soft": "rgba(245, 158, 11, 0.15)",
        "info": "#3B82F6",
        "info_soft": "rgba(59, 130, 246, 0.14)",
        "table_alt": "#141D2F",
        "log_bg": "#080D1A",
        "log_text": "#34D399",
    },
    "light": {
        "name": "light",
        "bg_app": "#F1F5F9",
        "bg_sidebar": "#FFFFFF",
        "bg_card": "#FFFFFF",
        "bg_elevated": "#F8FAFC",
        "bg_input": "#F8FAFC",
        "bg_hover": "#E2E8F0",
        "border": "#E2E8F0",
        "border_strong": "#CBD5E1",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "text_muted": "#94A3B8",
        "accent": "#10B981",
        "accent_hover": "#059669",
        "accent_soft": "rgba(16, 185, 129, 0.12)",
        "accent_text": "#047857",
        "danger": "#EF4444",
        "danger_hover": "#DC2626",
        "danger_soft": "rgba(239, 68, 68, 0.10)",
        "warning": "#F59E0B",
        "warning_hover": "#D97706",
        "warning_soft": "rgba(245, 158, 11, 0.12)",
        "info": "#2563EB",
        "info_soft": "rgba(37, 99, 235, 0.10)",
        "table_alt": "#F8FAFC",
        "log_bg": "#0F172A",
        "log_text": "#34D399",
    },
}


from src.app_paths import get_resource_path, get_temp_path

ASSETS_DIR = get_resource_path("assets")
APP_LOGO_PNG = os.path.join(ASSETS_DIR, "cnet_logo.png")
SRC_LOGO_PNG = get_resource_path("src", "logo.png")


def render_app_logo_pixmap(size: int = 128) -> QPixmap:
    """Render CNET WhatsApp Pro logo from src/logo.png with clean rounded-corner transparency."""
    if os.path.isfile(SRC_LOGO_PNG):
        src_pix = QPixmap(SRC_LOGO_PNG)
        if not src_pix.isNull():
            pix = QPixmap(size, size)
            pix.fill(Qt.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)

            clip = QPainterPath()
            radius = size * 0.19
            clip.addRoundedRect(QRectF(0.5, 0.5, size - 1.0, size - 1.0), radius, radius)
            p.setClipPath(clip)

            scaled = src_pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x_off = (size - scaled.width()) / 2.0
            y_off = (size - scaled.height()) / 2.0
            p.drawPixmap(QPointF(x_off, y_off), scaled)
            p.end()
            return pix

    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    s = size / 64.0
    p.scale(s, s)

    # Outer emerald-to-deep-teal squircle background
    grad = QLinearGradient(4, 4, 60, 60)
    grad.setColorAt(0.0, QColor("#34D399"))
    grad.setColorAt(0.45, QColor("#10B981"))
    grad.setColorAt(1.0, QColor("#047857"))

    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(QRectF(4, 4, 56, 56), 16, 16)

    # Subtle inner gloss border
    p.setPen(QPen(QColor(255, 255, 255, 55), 1.3))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(4.8, 4.8, 54.4, 54.4), 15.2, 15.2)

    # Crisp white speech bubble
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    bubble = QPainterPath()
    bubble.addRoundedRect(QRectF(13, 14, 38, 30), 11, 11)
    p.drawPath(bubble)

    # Bubble tail
    tail = QPainterPath()
    tail.moveTo(20, 42)
    tail.lineTo(14.5, 51)
    tail.lineTo(28.5, 43)
    tail.closeSubpath()
    p.drawPath(tail)

    # Broadcast send paper-plane inside bubble
    plane_grad = QLinearGradient(21, 22, 43, 38)
    plane_grad.setColorAt(0.0, QColor("#10B981"))
    plane_grad.setColorAt(1.0, QColor("#047857"))
    p.setBrush(plane_grad)
    plane = QPainterPath()
    plane.moveTo(21.5, 29.0)
    plane.lineTo(42.5, 21.5)
    plane.lineTo(35.0, 38.5)
    plane.lineTo(30.5, 31.5)
    plane.closeSubpath()
    p.drawPath(plane)

    # Subtle white wing fold line on paper-plane
    p.setPen(QPen(QColor("#FFFFFF"), 1.25, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(30.5, 31.5), QPointF(39.8, 23.2))

    # Sleek CNET pill badge tucked cleanly inside bottom-right corner
    p.setPen(QPen(QColor("#FFFFFF"), 1.2))
    p.setBrush(QColor("#0F172A"))
    p.drawRoundedRect(QRectF(28.5, 41.5, 26.0, 13.5), 5.0, 5.0)
    p.setPen(QColor("#34D399"))
    font = QFont("Helvetica Neue", 6, QFont.Black)
    font.setPointSizeF(5.8)
    p.setFont(font)
    p.drawText(QRectF(28.5, 41.5, 26.0, 13.5), Qt.AlignCenter, "CNET")

    p.end()
    return pix


def ensure_app_icon_files() -> str:
    """Return path to app logo PNG, writing to writable temp path if bundled assets dir is read-only."""
    if os.path.isfile(APP_LOGO_PNG):
        return APP_LOGO_PNG
    try:
        os.makedirs(ASSETS_DIR, exist_ok=True)
        pix = render_app_logo_pixmap(512)
        if pix.save(APP_LOGO_PNG, "PNG"):
            return APP_LOGO_PNG
    except Exception:
        pass
    fallback_png = get_temp_path("cnet_logo.png")
    try:
        pix = render_app_logo_pixmap(512)
        pix.save(fallback_png, "PNG")
        return fallback_png
    except Exception:
        pass
    return SRC_LOGO_PNG if os.path.isfile(SRC_LOGO_PNG) else APP_LOGO_PNG


def build_app_icon() -> QIcon:
    """Build a multi-resolution QIcon for window titlebars, dialogs, and taskbars/Dock."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256, 512):
        icon.addPixmap(render_app_logo_pixmap(sz))
    return icon


def apply_macos_dock_icon(png_path: str = ""):
    """Replace the default Python rocket icon in the macOS Dock with the app logo."""
    if sys.platform != "darwin":
        return
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return
    try:
        path = png_path or ensure_app_icon_files()
        if not os.path.exists(path):
            return

        import ctypes
        import ctypes.util

        appkit_path = ctypes.util.find_library("AppKit")
        objc_path = ctypes.util.find_library("objc") or "/usr/lib/libobjc.dylib"
        if not appkit_path or not os.path.exists(objc_path):
            return

        ctypes.CDLL(appkit_path)
        objc = ctypes.CDLL(objc_path)

        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p

        msg0 = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
        msg1 = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
        msg_str = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(
            ("objc_msgSend", objc)
        )

        NSApplication = objc.objc_getClass(b"NSApplication")
        NSImage = objc.objc_getClass(b"NSImage")
        NSString = objc.objc_getClass(b"NSString")
        if not (NSApplication and NSImage and NSString):
            return

        ns_app = msg0(NSApplication, objc.sel_registerName(b"sharedApplication"))
        ns_path = msg_str(NSString, objc.sel_registerName(b"stringWithUTF8String:"), path.encode("utf-8"))
        ns_img = msg0(NSImage, objc.sel_registerName(b"alloc"))
        ns_img = msg1(ns_img, objc.sel_registerName(b"initWithContentsOfFile:"), ns_path)
        if ns_app and ns_img:
            msg1(ns_app, objc.sel_registerName(b"setApplicationIconImage:"), ns_img)
    except Exception:
        pass


def get_stylesheet(theme_name: str = "dark") -> str:
    t = THEMES.get(theme_name, THEMES["dark"])
    return f"""
    QMainWindow, QDialog {{
        background-color: {t["bg_app"]};
        color: {t["text_primary"]};
        font-family: "Helvetica Neue", "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {t["text_primary"]};
        font-family: "Helvetica Neue", "Segoe UI", "Inter", sans-serif;
    }}

    #Sidebar {{
        background-color: {t["bg_sidebar"]};
        border-right: 1px solid {t["border"]};
    }}

    #HeaderBar {{
        background-color: {t["bg_card"]};
        border-bottom: 1px solid {t["border"]};
    }}

    QFrame#Card, QFrame[card="true"] {{
        background-color: {t["bg_card"]};
        border: 1px solid {t["border"]};
        border-radius: 12px;
    }}

    QLabel#PageTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {t["text_primary"]};
    }}

    QLabel#PageSubtitle {{
        font-size: 12px;
        color: {t["text_secondary"]};
    }}

    QLabel#SectionTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {t["text_primary"]};
    }}

    QLabel#MutedLabel {{
        font-size: 12px;
        color: {t["text_secondary"]};
    }}

    QLabel#BrandTitle {{
        font-size: 16px;
        font-weight: 800;
        color: {t["text_primary"]};
    }}

    QLabel#VersionPill {{
        background-color: {t["accent_soft"]};
        color: {t["accent_text"]};
        border-radius: 5px;
        padding: 1px 5px;
        font-size: 9px;
        font-weight: 700;
    }}

    /* Sidebar nav buttons */
    QPushButton[nav="true"] {{
        text-align: left;
        padding: 7px 10px;
        border-radius: 9px;
        border: none;
        background-color: transparent;
        color: {t["text_secondary"]};
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[nav="true"]:hover {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}
    QPushButton[nav="true"][active="true"] {{
        background-color: {t["accent_soft"]};
        color: {t["accent_text"]};
        border: 1px solid {t["accent"]};
    }}

    /* Standard & Variant Buttons */
    QPushButton {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 8px;
        padding: 6px 10px;
        font-weight: 600;
        font-size: 12.5px;
    }}
    QPushButton:hover {{
        background-color: {t["bg_hover"]};
    }}
    QPushButton:disabled {{
        opacity: 0.45;
        color: {t["text_muted"]};
    }}

    QPushButton[variant="primary"] {{
        background-color: {t["accent"]};
        color: #FFFFFF;
        border: none;
    }}
    QPushButton[variant="primary"]:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton[variant="primary"]:disabled {{
        background-color: {t["border_strong"]};
        color: {t["text_muted"]};
    }}

    QPushButton[variant="warning"] {{
        background-color: {t["warning"]};
        color: #111827;
        border: none;
    }}
    QPushButton[variant="warning"]:hover {{
        background-color: {t["warning_hover"]};
    }}
    QPushButton[variant="warning"]:disabled {{
        background-color: {t["warning"]};
        color: #111827;
        border: none;
    }}

    QPushButton[variant="danger"] {{
        background-color: {t["danger"]};
        color: #FFFFFF;
        border: none;
    }}
    QPushButton[variant="danger"]:hover {{
        background-color: {t["danger_hover"]};
    }}
    QPushButton[variant="danger"]:disabled {{
        background-color: {t["danger"]};
        color: #FFFFFF;
        border: none;
    }}

    /* Keep campaign controls visibly colored in every state. */
    QPushButton#CampaignStartButton,
    QPushButton#CampaignStartButton:disabled {{
        background-color: {t["accent_soft"]};
        color: {t["accent_text"]};
        border: 1px solid {t["accent_text"]};
        border-radius: 8px;
    }}
    QPushButton#CampaignStartButton:hover {{ background-color: {t["bg_hover"]}; }}
    QPushButton#CampaignPauseButton,
    QPushButton#CampaignPauseButton:disabled {{
        background-color: {t["warning_soft"]};
        color: {t["warning_hover"]};
        border: 1px solid {t["warning_hover"]};
        border-radius: 8px;
    }}
    QPushButton#CampaignPauseButton:hover {{ background-color: {t["bg_hover"]}; }}
    QPushButton#CampaignStopButton,
    QPushButton#CampaignStopButton:disabled {{
        background-color: {t["danger_soft"]};
        color: {t["danger_hover"]};
        border: 1px solid {t["danger_hover"]};
        border-radius: 8px;
    }}
    QPushButton#CampaignStopButton:hover {{ background-color: {t["bg_hover"]}; }}

    QPushButton[variant="ghost"] {{
        background-color: transparent;
        border: 1px solid {t["border"]};
        color: {t["text_secondary"]};
    }}
    QPushButton[variant="ghost"]:hover {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}

    /* Filter chips */
    QPushButton[chip="true"] {{
        padding: 5px 12px;
        border-radius: 14px;
        font-size: 12px;
        font-weight: 600;
        background-color: {t["bg_elevated"]};
        border: 1px solid {t["border"]};
        color: {t["text_secondary"]};
    }}
    QPushButton[chip="true"]:hover {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}
    QPushButton[chip="true"][active="true"] {{
        background-color: {t["accent_soft"]};
        border: 1px solid {t["accent"]};
        color: {t["accent_text"]};
    }}

    /* Inputs */
    QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {{
        background-color: {t["bg_input"]};
        color: {t["text_primary"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {t["accent"]};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 1px solid {t["accent"]};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t["bg_card"]};
        color: {t["text_primary"]};
        border: 1px solid {t["border_strong"]};
        selection-background-color: {t["accent_soft"]};
        selection-color: {t["accent_text"]};
    }}

    QCheckBox {{
        spacing: 8px;
        color: {t["text_primary"]};
        font-weight: 500;
    }}
    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1px solid {t["border_strong"]};
        background-color: {t["bg_input"]};
    }}
    QCheckBox::indicator:checked {{
        background-color: {t["accent"]};
        border-color: {t["accent"]};
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: none;
        background-color: transparent;
        padding-top: 8px;
    }}
    QTabBar::tab {{
        background-color: {t["bg_elevated"]};
        color: {t["text_secondary"]};
        border: 1px solid {t["border"]};
        padding: 8px 16px;
        margin-right: 6px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 12.5px;
    }}
    QTabBar::tab:selected {{
        background-color: {t["accent"]};
        color: #FFFFFF;
        border-color: {t["accent"]};
    }}
    QTabBar::tab:hover:!selected {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}

    /* Progress Bar */
    QProgressBar {{
        background-color: {t["bg_elevated"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        height: 10px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {t["accent"]};
        border-radius: 5px;
        min-width: 2px;
    }}

    /* Table View */
    QTableView {{
        background-color: {t["bg_card"]};
        alternate-background-color: {t["table_alt"]};
        color: {t["text_primary"]};
        border: 1px solid {t["border"]};
        border-radius: 10px;
        gridline-color: {t["border"]};
        selection-background-color: {t["accent_soft"]};
        selection-color: {t["text_primary"]};
        outline: 0;
    }}
    QTableView::item {{
        padding: 6px 10px;
        border-bottom: 1px solid {t["border"]};
    }}
    QHeaderView::section {{
        background-color: {t["bg_elevated"]};
        color: {t["text_secondary"]};
        border: none;
        border-bottom: 1px solid {t["border_strong"]};
        padding: 8px 10px;
        font-weight: 700;
        font-size: 12px;
    }}

    /* Terminal Log Box */
    QPlainTextEdit#LogConsole {{
        background-color: {t["log_bg"]};
        color: {t["log_text"]};
        border: 1px solid {t["border"]};
        border-radius: 10px;
        font-family: "Menlo", "Consolas", monospace;
        font-size: 11.5px;
        padding: 10px;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["border_strong"]};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {t["border_strong"]};
        border-radius: 4px;
        min-width: 24px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QToolTip {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 6px;
        padding: 6px 8px;
    }}
    """
