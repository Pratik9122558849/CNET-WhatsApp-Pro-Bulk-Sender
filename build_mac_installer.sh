#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
# Use a project-local PyInstaller cache to avoid stale or permission-locked user caches.
export PYINSTALLER_CONFIG_DIR="${PYINSTALLER_CONFIG_DIR:-${ROOT_DIR}/build/pyinstaller_config}"

APP_NAME="CNET WhatsApp Pro – Bulk Sender.app"
APP_BUNDLE="dist/${APP_NAME}"
VERSION="${APP_VERSION:-1.0.0}"
IDENTIFIER="com.cnetinfosystem.whatsapppro"

DMG_PATH="dist/CNET-WhatsApp-Pro-Bulk-Sender-v${VERSION}-macOS.dmg"
PKG_PATH="dist/CNET-WhatsApp-Pro-Bulk-Sender-v${VERSION}-Installer.pkg"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[ERROR] build_mac_installer.sh must be run on macOS."
  exit 1
fi

# 1. Build .app via PyInstaller if missing or --rebuild passed
if [[ "${1:-}" == "--rebuild" ]] || [[ ! -d "$APP_BUNDLE" ]]; then
  if [[ -x ".venv/bin/pyinstaller" ]]; then
    PYI=".venv/bin/pyinstaller"
  elif command -v pyinstaller >/dev/null 2>&1; then
    PYI="pyinstaller"
  else
    echo "[ERROR] PyInstaller not found. Activate .venv or install pyinstaller."
    exit 1
  fi
  echo "==> Building ${APP_NAME} with PyInstaller..."
  "$PYI" --noconfirm --clean CNET-WhatsApp-Pro-Bulk-Sender-releases.spec
fi

if [[ ! -d "$APP_BUNDLE" ]]; then
  echo "[ERROR] Missing ${APP_BUNDLE}"
  exit 1
fi

# Ensure ad-hoc signature is valid before packaging
echo "==> Verifying .app bundle signature..."
if ! codesign --verify --deep --strict "$APP_BUNDLE" >/dev/null 2>&1; then
  codesign --force --deep --sign - "$APP_BUNDLE"
fi

WORK_DIR="$(mktemp -d /tmp/cnet_mac_installer.XXXXXX)"
cleanup() {
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

# 2. Build macOS Installer Wizard (.pkg) with option to install into /Applications or ~/Applications
echo "==> Building macOS Installer package (.pkg)..."
COMP_PKG="${WORK_DIR}/component.pkg"
RES_DIR="${WORK_DIR}/resources"
mkdir -p "$RES_DIR"

cat > "${RES_DIR}/welcome.html" <<'HTML'
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
body { font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; font-size: 13px; color: #1e293b; line-height: 1.5; }
h2 { color: #059669; margin-bottom: 8px; }
</style></head>
<body>
<h2>CNET WhatsApp Pro – Bulk Sender v${VERSION}</h2>
<p>This installer places <strong>CNET WhatsApp Pro – Bulk Sender.app</strong> into your <strong>Applications</strong> folder.</p>
<ul>
  <li>No Python installation required.</li>
  <li>Supports Bulk Text &amp; Image messaging, Smart Contact Batches, WhatsApp Number Verification, and Campaign History.</li>
  <li>Requires Google Chrome installed for WhatsApp Web automation.</li>
</ul>
<p>Click <strong>Continue</strong> to choose an install location (All Users <code>/Applications</code> or Current User <code>~/Applications</code>).</p>
</body>
</html>
HTML

cat > "${RES_DIR}/conclusion.html" <<'HTML'
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
body { font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; font-size: 13px; color: #1e293b; line-height: 1.5; }
h2 { color: #059669; margin-bottom: 8px; }
</style></head>
<body>
<h2>Installation Complete</h2>
<p><strong>CNET WhatsApp Pro – Bulk Sender</strong> has been installed in your Applications folder.</p>
<p>You can launch it from <strong>Launchpad</strong>, <strong>Spotlight</strong>, or <strong>Applications</strong>.</p>
<p style="color:#64748b;font-size:12px;">Developed by Pratik Shourabh · CNET Infosystem</p>
</body>
</html>
HTML

cat > "${WORK_DIR}/distribution.xml" <<XML
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
    <title>CNET WhatsApp Pro – Bulk Sender v${VERSION}</title>
    <options customize="never" require-scripts="false" hostArchitectures="arm64,x86_64"/>
    <domains enable_anywhere="false" enable_currentUserHome="true" enable_localSystem="true"/>
    <welcome file="welcome.html" mime-type="text/html"/>
    <conclusion file="conclusion.html" mime-type="text/html"/>
    <choices-outline>
        <line choice="default">
            <line choice="${IDENTIFIER}"/>
        </line>
    </choices-outline>
    <choice id="default"/>
    <choice id="${IDENTIFIER}" visible="false">
        <pkg-ref id="${IDENTIFIER}"/>
    </choice>
    <pkg-ref id="${IDENTIFIER}" version="${VERSION}" onConclusion="none">component.pkg</pkg-ref>
</installer-gui-script>
XML

pkgbuild \
  --component "$APP_BUNDLE" \
  --install-location "/Applications" \
  --identifier "$IDENTIFIER" \
  --version "$VERSION" \
  "$COMP_PKG"

rm -f "$PKG_PATH"
productbuild \
  --distribution "${WORK_DIR}/distribution.xml" \
  --resources "$RES_DIR" \
  --package-path "$WORK_DIR" \
  "$PKG_PATH"

# 3. Build macOS Drag-and-Drop Disk Image (.dmg)
echo "==> Building macOS Disk Image (.dmg)..."
DMG_STAGE="${WORK_DIR}/dmg_stage"
mkdir -p "$DMG_STAGE"

cp -R "$APP_BUNDLE" "$DMG_STAGE/"
ln -s /Applications "${DMG_STAGE}/Applications"

cat > "${DMG_STAGE}/Install to Applications.command" <<'CMD'
#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="CNET WhatsApp Pro – Bulk Sender.app"
SRC_APP="${SCRIPT_DIR}/${APP_NAME}"

if [[ ! -d "$SRC_APP" ]]; then
  osascript -e 'display alert "Installer Error" message "Could not find CNET WhatsApp Pro – Bulk Sender.app next to this installer." as critical'
  exit 1
fi

CHOICE=$(osascript <<'APPLESCRIPT'
set choiceResult to button returned of (display dialog "Install CNET WhatsApp Pro – Bulk Sender v__APP_VERSION__ into Applications?" buttons {"Cancel", "User (~/Applications)", "All Users (/Applications)"} default button "All Users (/Applications)" with title "CNET WhatsApp Pro Installer")
return choiceResult
APPLESCRIPT
) || exit 0

if [[ "$CHOICE" == "All Users (/Applications)" ]]; then
  DEST_DIR="/Applications"
else
  DEST_DIR="${HOME}/Applications"
  mkdir -p "$DEST_DIR"
fi

DEST_APP="${DEST_DIR}/${APP_NAME}"

if [[ -w "$DEST_DIR" ]]; then
  rm -rf "$DEST_APP"
  ditto "$SRC_APP" "$DEST_APP"
  xattr -dr com.apple.quarantine "$DEST_APP" >/dev/null 2>&1 || true
else
  osascript -e "do shell script \"rm -rf '${DEST_APP}' && ditto '${SRC_APP}' '${DEST_APP}' && (xattr -dr com.apple.quarantine '${DEST_APP}' || true)\" with administrator privileges"
fi

LAUNCH=$(osascript <<APPLESCRIPT
set btn to button returned of (display dialog "CNET WhatsApp Pro – Bulk Sender has been installed to ${DEST_DIR}." buttons {"Done", "Open App"} default button "Open App" with title "Installation Complete")
return btn
APPLESCRIPT
) || true

if [[ "${LAUNCH:-}" == "Open App" ]]; then
  open -a "$DEST_APP"
fi
CMD
sed -i '' "s/__APP_VERSION__/${VERSION}/g" "${DMG_STAGE}/Install to Applications.command"
chmod +x "${DMG_STAGE}/Install to Applications.command"

if [[ -f "assets/cnet_logo.icns" ]]; then
  cp "assets/cnet_logo.icns" "${DMG_STAGE}/.VolumeIcon.icns"
fi

# Build the compressed image directly from the staged payload; this avoids a
# temporary writable image and its fragile attach/convert cycle.
rm -f "$DMG_PATH"
hdiutil create \
  -srcfolder "$DMG_STAGE" \
  -volname "CNET WhatsApp Pro – Bulk Sender" \
  -fs HFS+ \
  -format UDZO \
  -imagekey zlib-level=9 \
  "$DMG_PATH" >/dev/null

echo ""
echo "[SUCCESS] macOS Installers created:"
echo "  1) Disk Image (Drag to Applications / 1-click installer): ${DMG_PATH}"
echo "  2) macOS Installer Wizard (.pkg):                        ${PKG_PATH}"
ls -lh "$DMG_PATH" "$PKG_PATH"
