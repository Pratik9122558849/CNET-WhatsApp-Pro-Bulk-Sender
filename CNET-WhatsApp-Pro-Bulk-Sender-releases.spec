# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_all

APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")

block_cipher = None

datas = [
    ("src/lang/translations.json", "src/lang"),
    ("src/logging.ini", "src"),
    ("src/logo.png", "src"),
    ("src/logo.ico", "src"),
    ("assets/cnet_logo.png", "assets"),
    ("assets/cnet_logo.icns", "assets"),
]
# Filter only existing paths so spec never fails if an optional file is missing
datas = [(src_p, dst_p) for src_p, dst_p in datas if os.path.exists(src_p)]

hiddenimports = [
    "PyQt5.sip",
    "pythonjsonlogger",
    "pythonjsonlogger.jsonlogger",
    "src.logcolor",
    "src.dpi",
    "src.app_paths",
    "xlrd",
    "pyperclip",
    "chromedriver_autoinstaller",
]

# Selenium loads some browser modules dynamically; collect them so frozen builds
# retain modules such as selenium.webdriver.chrome.options.
selenium_datas, selenium_binaries, selenium_hiddenimports = collect_all("selenium")
datas += selenium_datas
hiddenimports += selenium_hiddenimports

if sys.platform == "darwin":
    icon_file = "assets/cnet_logo.icns" if os.path.exists("assets/cnet_logo.icns") else None
else:
    icon_file = "src/logo.ico" if os.path.exists("src/logo.ico") else None

a = Analysis(
    ["CNET-WhatsApp-Pro-Bulk-Sender-releases.py"],
    pathex=["."],
    binaries=selenium_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CNET-WhatsApp-Pro-Bulk-Sender-releases",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="CNET-WhatsApp-Pro-Bulk-Sender-releases",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="CNET WhatsApp Pro – Bulk Sender.app",
        icon=icon_file,
        bundle_identifier="com.cnetinfosystem.whatsapppro",
        info_plist={
            "CFBundleName": "CNET WhatsApp Pro – Bulk Sender",
            "CFBundleDisplayName": "CNET WhatsApp Pro – Bulk Sender",
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": APP_VERSION,
            "NSHighResolutionCapable": True,
        },
    )
