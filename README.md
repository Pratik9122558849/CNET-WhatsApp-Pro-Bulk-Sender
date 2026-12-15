<div align="center">
  <img src="src/logo.png" alt="CNET WhatsApp Pro Logo" width="110" />
  <h1>CNET WhatsApp Pro – Bulk Sender</h1>
  <p><strong>Version 1.0</strong> &bull; Automated WhatsApp Number Verification, Smart Contact Batching &amp; Bulk Messaging Suite</p>
  <p>Built with Python, PyQt5, Selenium &amp; SQLite &bull; English &amp; हिन्दी (Hindi) Support</p>
</div>

---

## Overview

**CNET WhatsApp Pro – Bulk Sender** is a desktop automation application for verifying WhatsApp availability, managing persistent contact batches, and sending bulk text or image/video messages with captions through WhatsApp Web.

All contacts, uploaded batches, guest names, WhatsApp availability statuses, and sent campaign message logs are stored locally in SQLite so your data and campaign history persist across app restarts.

---

## Screenshots

### Dashboard & Live Contact Selection
![Dashboard](screenshot/Screenshot%202026-12-07%20at%2011.42.58%E2%80%AFPM.png)

### Campaigns History & Message Details Inspector
![Campaigns History](screenshot/Screenshot%202026-12-07%20at%2011.43.59%E2%80%AFPM.png)

### Number Range Generator & Credits Page
![Number Range Generator and Credits](screenshot/Screenshot%202026-12-07%20at%2011.43.36%E2%80%AFPM.png)

---

## Key Features

### 1. WhatsApp Number Checker & Guest Name Discovery
- **Accurate Number Validation**: Opens chats via WhatsApp Web and distinguishes valid WhatsApp accounts from invalid/non-WhatsApp numbers.
- **Automatic Guest Name Fetching**: Reads the WhatsApp Web chat header (`#main header`) to populate missing contact names automatically (without overwriting custom names imported from Excel/CSV).
- **Auto-Uncheck Unavailable Numbers**: Contacts confirmed as **Not on WA** are automatically marked `not_available` and unchecked so subsequent message runs only target reachable contacts.

### 2. Bulk Text & Image/Media Messaging
- **Text Broadcasts**: Send multi-line messages (with Unicode/emoji support) using configurable random delays (`min` – `max` seconds) between contacts.
- **Media + Caption Broadcasts**: Upload images or videos (`.jpg`, `.jpeg`, `.png`, `.mp4`) via WhatsApp Web's attachment flow, add an optional caption, and verify send completion before moving on.
- **Live Controls**: Pause, resume, or stop running campaigns anytime with real-time progress bar, KPI cards, donut chart, elapsed time, speed (`/min`), and ETA.

### 3. Smart Persistent Contact & Batch Manager
- **Persistent SQLite Storage (`temp/contacts.db`)**: Contacts and batches automatically reload whenever the app starts.
- **Flexible Import (Phone + Optional Name)**:
  - Supports **CSV**, **XLS**, **XLSX**, **Manual Paste** (e.g. `Rahul Sharma, 919876543210` or phone-only), and **Number Range Generator**.
  - Name column is completely **optional**—single-column phone lists and multi-column spreadsheets both work out of the box.
- **Batch Grouping**: Assign a custom **Batch Name** on import/generation (or auto-name from filename/timestamp) and switch between **All Batches** or any individual batch.
- **Smart Checkbox Targeting**:
  - Check or uncheck individual contacts directly in the table.
  - One-click **Select All**, **Deselect All**, and **Select WA Available** actions.
  - **Start** executes strictly on the currently checked contacts in the selected batch.
- **CSV Export**: Export all, successful, or failed contacts with `Number`, `Name`, `Batch`, `WhatsApp`, `Action`, `Result`, and `Selected` columns.

### 4. Campaigns History Menu
- **Persistent Send Logs (`temp/campaigns.db`)**: Every sent text or media campaign message is saved with:
  - **Timestamp**
  - **Phone Number**
  - **Message / Caption Text**
  - **Media Attachment** (with thumbnail preview in the inspector pane)
  - **Delivery Status**: `✓✓ Double Tick`, `✓ Single Tick`, `● Sent`, or `✕ Error`
- Filter by campaign run, delivery status, or search text, and export logs to CSV.

### 5. Bilingual UI, Themes & Session Persistence
- **2 Languages**: Instant switching between **English (`EN`)** and **Hindi (`हिन्दी`)**.
- **Dark & Light Modes**: High-DPI modern PyQt5 interface with custom app & macOS Dock branding.
- **Remember WhatsApp Web Session**: Persists Chrome profile (`temp/chrome_profile`) so you don't have to scan the QR code every run.

---

## Requirements

- **Python** 3.10+ (tested on Python 3.14)
- **Google Chrome** installed (ChromeDriver is managed automatically via `chromedriver-autoinstaller`)
- Python packages listed in [`requirements.txt`](requirements.txt)

---

## Installation & Quick Start

1. **Clone the repository**
   ```bash
   git clone https://github.com/Pratik9122558849/CNET-WhatsApp-Pro-Bulk-Sender.git
   cd CNET-WhatsApp-Pro-Bulk-Sender
   ```

2. **Create and activate a virtual environment**
   ```bash
   python3 -m venv .venv
   # macOS / Linux:
   source .venv/bin/activate
   # Windows:
   # .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**
   ```bash
   python main.py
   ```

---

## Build Standalone Executable (No Python Required)

You can run the packaged standalone build on machines without Python installed (Google Chrome still needs to be installed on the target PC for WhatsApp Web automation).

- **Option A — Build and release from GitHub Actions**:
  Open the **Actions** tab on GitHub (`Build desktop apps`) and choose **Run workflow**. Enter a numeric version such as `1.2.0`; the workflow builds the Windows app/installer and macOS `.dmg`/`.pkg`, then creates a `v1.2.0` GitHub Release with all installers attached. Pushing a `v*` tag also builds and publishes that tagged version. Pushes to `main`/`master` create downloadable build artifacts without publishing a release. Selenium is included in both frozen apps; the Windows build also bundles Chrome for Testing and its matching ChromeDriver. The macOS app uses Chrome installed on the target Mac.
- **Option B — Build a Windows app and setup installer**:
  Install [Inno Setup 6](https://jrsoftware.org/isinfo.php) on a Windows 10/11 x64 build machine with internet access, then double-click `build_exe.bat`. The script downloads the current matching Chrome for Testing and ChromeDriver Windows x64 builds, then creates the standalone app folder under `dist/` and the install wizard at `dist/installer/CNET-WhatsApp-Pro-Bulk-Sender-Setup-v1.0.exe`. The installer includes the portable browser, app icon, CNET Infosystem publisher details, Start Menu shortcut, optional desktop shortcut, and an option to launch after installation. The executable's file properties identify CNET Infosystem and developer Pratik Shourabh. Because it includes Chrome, the installer is substantially larger than the app-only build; rebuild periodically to bundle browser security updates.

  To build only the standalone app without creating an installer, run:
  ```bat
  pyinstaller --noconfirm --clean --onedir --windowed --icon=src/logo.ico ^
    --add-data "src\lang\translations.json;src\lang" ^
    --add-data "src\logging.ini;src" ^
    --add-data "src\logo.png;src" ^
    --add-data "src\logo.ico;src" ^
    --add-data "assets\cnet_logo.png;assets" ^
    --hidden-import=pythonjsonlogger.jsonlogger ^
    --hidden-import=src.logcolor ^
    --hidden-import=PyQt5.sip --collect-all selenium ^
    CNET-WhatsApp-Pro-Bulk-Sender-releases.py
  ```
- **Option C — Cross-platform spec build (Windows `.exe` on Windows / `.app` on macOS)**:
  ```bash
  pyinstaller --noconfirm --clean CNET-WhatsApp-Pro-Bulk-Sender-releases.spec
  ```
- **Option D — macOS Installer (`.dmg` Drag-to-Applications & `.pkg` Installer Wizard)**:
  ```bash
  ./build_mac_installer.sh --rebuild
  ```
  Generates in `dist/`:
  - `CNET-WhatsApp-Pro-Bulk-Sender-v1.0-macOS.dmg` (includes drag-to-`Applications` shortcut + `Install to Applications.command`)
  - `CNET-WhatsApp-Pro-Bulk-Sender-v1.0-Installer.pkg` (native macOS Installer wizard with option for All Users `/Applications` or Current User `~/Applications`)

---

## Quick Usage Guide

1. **Set Country Code (Optional)**: Enter your default country prefix (e.g., `+91`, `91`, `+1`) in the bottom-left sidebar before importing local phone numbers.
2. **Import or Generate Contacts**:
   - Click **Import** to upload a `.csv`, `.xls`, or `.xlsx` file (with or without a Guest Name column) or paste numbers manually, and optionally give the upload a **Batch Name**.
   - Or click **Generate** to create sequential number ranges inside a batch.
3. **Select Batch & Contacts**:
   - Use the **Batch** dropdown to view **All Batches** or filter to a specific uploaded batch.
   - Use checkboxes or **Select All / Deselect All / Select WA Available** to choose your target contacts.
4. **Check WhatsApp Availability (Recommended First Step)**:
   - On the **Dashboard**, select the **Check** tab and click **Start**.
   - Scan the WhatsApp Web QR code in Chrome if not already logged in.
   - Valid numbers are marked **Available** (with guest names fetched where available), while non-WhatsApp numbers are marked **Not on WA** and automatically unchecked.
5. **Send Messages or Images**:
   - Switch to **Message** or **Image** tab, compose your message/caption (and pick media if sending images), set min/max delay seconds, and click **Start**.
   - Only the currently checked contacts in the selected batch will be messaged.
6. **Review Campaigns & Logs**:
   - Open **Campaigns** in the sidebar to inspect every message's timestamp, content, image preview, and delivery tick status (`✓✓`, `✓`, `●`, `✕`) or export to CSV.

---

## Project Structure

```text
bulk_whatsapp_sender/
├── main.py                   # Application entry point, High-DPI & icon initialization
├── browserCtrl.py            # Selenium WhatsApp Web automation worker (QThread)
├── appLog.py                 # Application logging configuration
├── requirements.txt          # Python dependencies
├── src/
│   ├── dpi.py                # High-DPI scaling helper
│   ├── logo.png              # Application logo & Dock/window icon source
│   └── lang/
│       └── translations.json # English (en) & Hindi (hi) base translations
└── ui_modern/
    ├── main_window.py        # Main PyQt5 window (Dashboard, Campaigns, Contacts, Logs, Credits)
    ├── widgets.py            # KPI cards, Donut chart, StatusPill, Contacts & Campaign table models
    ├── dialogs.py            # Import, Number Generator & Saved Sessions dialogs
    ├── data_utils.py         # CSV/XLS/XLSX/manual parsers + SQLite ContactsStore & CampaignHistoryStore
    ├── i18n.py               # Bilingual EN/HI translator
    └── theme.py              # Dark/Light QSS themes & app icon rendering
```

---

## Local Storage

Runtime files are stored locally under `temp/` (created automatically on first launch):
- `temp/contacts.db` — Saved contact batches, guest names, WhatsApp availability, and checkbox states.
- `temp/campaigns.db` — Campaign runs and per-message delivery logs.
- `temp/chrome_profile/` — Persistent Chrome profile for WhatsApp Web login.
- `temp/cache/` — Legacy/cached WhatsApp Web session exports.

---

## Credits

- **Company**: [CNET Infosystem](https://www.cnetinfosystem.com/)
- **Developer**: **Pratik Shourabh**
  - GitHub: [github.com/Pratik9122558849](https://github.com/Pratik9122558849)
  - Profile & Social Links: [about.me/pratikshourabh](https://about.me/pratikshourabh)

---

## Disclaimer

This tool automates WhatsApp Web via your own browser session for legitimate customer communication and contact verification. Please follow WhatsApp's Terms of Service and avoid unsolicited spam; excessive automated messaging can result in account restrictions by WhatsApp.
