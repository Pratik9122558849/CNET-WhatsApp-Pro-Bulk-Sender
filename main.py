import sys
from PyQt5.QtWidgets import QApplication

from src import dpi  # noqa: F401 - enables High-DPI scaling before QApplication
from appLog import log
from ui_modern.main_window import ModernMainWindow
from ui_modern.theme import apply_macos_dock_icon, build_app_icon, ensure_app_icon_files


def main():
    log.info("===== CNET WhatsApp Pro – Bulk Sender v1.0 =====")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "CNET.WhatsAppPro.BulkSender.1.0"
            )
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("CNET WhatsApp Pro – Bulk Sender")
    app.setApplicationDisplayName("CNET WhatsApp Pro – Bulk Sender")
    app.setApplicationVersion("1.0")
    app.setOrganizationName("CNET")

    png_path = ensure_app_icon_files()
    icon = build_app_icon()
    app.setWindowIcon(icon)
    apply_macos_dock_icon(png_path)

    window = ModernMainWindow()
    window.showMaximized()
    # Re-apply after window creation so macOS keeps custom Dock icon instead of Python rocket
    apply_macos_dock_icon(png_path)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
