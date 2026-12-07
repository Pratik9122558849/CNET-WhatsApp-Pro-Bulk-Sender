import json
import os


EXTRA_STRINGS = {
    "app_title": {"en": "CNET WhatsApp Pro – Bulk Sender", "hi": "CNET WhatsApp Pro – Bulk Sender"},
    "brand_name": {"en": "CNET WhatsApp Pro", "hi": "CNET WhatsApp Pro"},
    "brand_sub": {"en": "Bulk Sender", "hi": "बल्क सेंडर"},
    "nav_dashboard": {"en": "Dashboard", "hi": "डैशबोर्ड"},
    "nav_campaigns": {"en": "Campaigns", "hi": "अभियान"},
    "nav_contacts": {"en": "Contacts", "hi": "संपर्क"},
    "nav_logs": {"en": "Activity Logs", "hi": "गतिविधि लॉग"},
    "nav_credits": {"en": "Credits", "hi": "क्रेडिट और परिचय"},
    "header_campaigns_sub": {
        "en": "Check WhatsApp availability and send targeted broadcasts with live progress",
        "hi": "लाइव प्रगति के साथ WhatsApp उपलब्धता जांचें और बल्क संदेश भेजें",
    },
    "header_campaign_history_sub": {
        "en": "All sent messages stored with timestamp, number, message/image & delivery status",
        "hi": "समय, नंबर, संदेश, इमेज और डिलीवरी स्थिति के साथ सभी भेजे गए संदेश",
    },
    "header_contacts_sub": {
        "en": "Import, generate, search, filter, and export your contact lists",
        "hi": "अपनी संपर्क सूची इम्पोर्ट, जनरेट, खोज, फ़िल्टर और एक्सपोर्ट करें",
    },
    "header_logs_sub": {
        "en": "Real-time execution logs and browser status events",
        "hi": "रियल-टाइम निष्पादन लॉग और ब्राउज़र स्थिति विवरण",
    },
    "theme_dark": {"en": "Dark Mode", "hi": "डार्क मोड"},
    "theme_light": {"en": "Light Mode", "hi": "लाइट मोड"},
    "country_code": {"en": "Country Code", "hi": "देश कोड"},
    "pause": {"en": "Pause", "hi": "रोकें (Pause)"},
    "resume": {"en": "Resume", "hi": "जारी रखें"},
    "remember_session": {"en": "Remember WhatsApp Web Session", "hi": "WhatsApp Web सेशन याद रखें"},
    "progress_title": {"en": "Live Campaign Progress & Analytics", "hi": "लाइव अभियान प्रगति और विश्लेषण"},
    "eta_label": {"en": "ETA", "hi": "अनुमानित समय"},
    "elapsed_label": {"en": "Elapsed", "hi": "बीता समय"},
    "speed_label": {"en": "Speed", "hi": "गति"},
    "filter_all": {"en": "All", "hi": "सभी"},
    "filter_pending": {"en": "Pending", "hi": "लंबित"},
    "filter_success": {"en": "Success", "hi": "सफल"},
    "filter_failed": {"en": "Failed", "hi": "असफल"},
    "search_placeholder": {"en": "Search phone number...", "hi": "फ़ोन नंबर खोजें..."},
    "status_idle": {"en": "Idle", "hi": "तैयार"},
    "status_initializing": {"en": "Starting Browser", "hi": "ब्राउज़र शुरू हो रहा है"},
    "status_waiting_login": {"en": "Waiting QR Login", "hi": "QR लॉगिन की प्रतीक्षा"},
    "status_running": {"en": "Running", "hi": "चल रहा है"},
    "status_paused": {"en": "Paused", "hi": "रुका हुआ"},
    "status_completed": {"en": "Completed", "hi": "पूर्ण हुआ"},
    "status_stopped": {"en": "Stopped", "hi": "रोका गया"},
    "stat_total_sub": {"en": "Contacts loaded", "hi": "लोड किए गए संपर्क"},
    "stat_reviewed_sub": {"en": "Processed so far", "hi": "अब तक जांचे गए"},
    "stat_success_sub": {"en": "Valid / Delivered", "hi": "मान्य / भेजे गए"},
    "stat_failed_sub": {"en": "Invalid / Failed", "hi": "अमान्य / असफल"},
    "export_all": {"en": "Export All", "hi": "सभी एक्सपोर्ट करें"},
    "export_success": {"en": "Export Valid / Sent", "hi": "सफल एक्सपोर्ट करें"},
    "export_failed": {"en": "Export Failed", "hi": "असफल एक्सपोर्ट करें"},
    "copy_logs": {"en": "Copy Logs", "hi": "लॉग कॉपी करें"},
    "clear_logs": {"en": "Clear Logs", "hi": "लॉग साफ़ करें"},
    "delay_sec": {"en": "sec", "hi": "सेकंड"},
    "chars_count": {"en": "characters", "hi": "अक्षर"},
    "no_image_selected": {"en": "No image selected", "hi": "कोई इमेज नहीं चुनी गई"},
    "sessions_title": {"en": "Saved WhatsApp Sessions", "hi": "सहेजे गए WhatsApp सेशन"},
    "sessions_desc": {
        "en": "Manage cached WhatsApp Web sessions stored in temp/cache. Clearing stale sessions forces a fresh QR login.",
        "hi": "temp/cache में सहेजे गए WhatsApp Web सेशन प्रबंधित करें। पुराना सेशन हटाने से नया QR लॉगिन होगा।",
    },
    "delete_selected": {"en": "Delete Selected", "hi": "चयनित हटाएं"},
    "close": {"en": "Close", "hi": "बंद करें"},
    "no_sessions": {"en": "No cached sessions found yet.", "hi": "अभी तक कोई सहेजा गया सेशन नहीं मिला।"},
    "import_title": {"en": "Import Contacts", "hi": "संपर्क इम्पोर्ट करें"},
    "tab_import_file": {"en": "From File (CSV / Excel)", "hi": "फ़ाइल से (CSV / Excel)"},
    "tab_import_manual": {"en": "Manual Paste", "hi": "मैन्युअल पेस्ट"},
    "manual_count_hint": {"en": "lines entered", "hi": "पंक्तियाँ दर्ज"},
    "generate_title": {"en": "Number Range Generator", "hi": "नंबर रेंज जनरेटर"},
    "generate_preview": {"en": "Range preview", "hi": "रेंज पूर्वावलोकन"},
    "confirm_clear": {"en": "Clear all loaded contacts from the current list?", "hi": "क्या वर्तमान सूची के सभी संपर्क साफ़ करें?"},
    "header_credits_sub": {
        "en": "Application overview, company profile, and developer social links",
        "hi": "ऐप परिचय, कंपनी प्रोफ़ाइल और डेवलपर सोशल लिंक",
    },
    "credits_app_tagline": {
        "en": "Reach • Engage • Grow — Bulk WhatsApp Verification & Messaging Suite",
        "hi": "पहुंचें • जुड़ें • बढ़ें — बल्क WhatsApp सत्यापन और संदेश सुइट",
    },
    "credits_company_badge": {"en": "COMPANY", "hi": "कंपनी"},
    "credits_company_desc": {
        "en": "Building Digital Success Since 2000 (25+ Years Experience) — Digital Marketing, SEO, GEO (AI Search Optimization), Website & Custom Software Development.",
        "hi": "2000 से डिजिटल सफलता का निर्माण (25+ वर्षों का अनुभव) — डिजिटल मार्केटिंग, SEO, GEO (AI सर्च ऑप्टिमाइज़ेशन), वेबसाइट और कस्टम सॉफ्टवेयर डेवलपमेंट।",
    },
    "credits_visit_website": {"en": "Visit Company Website", "hi": "कंपनी वेबसाइट देखें"},
    "credits_dev_badge": {"en": "DEVELOPER", "hi": "डेवलपर"},
    "credits_dev_role": {
        "en": "Web Developer, Software Engineer & Project Manager",
        "hi": "वेब डेवलपर, सॉफ्टवेयर इंजीनियर और प्रोजेक्ट मैनेजर",
    },
    "credits_dev_bio": {
        "en": "PHP & Python full-stack developer focused on reliable, scalable products, browser & desktop automation, CRM/API integrations, and database performance.",
        "hi": "विश्वसनीय और स्केलेबल उत्पाद, ब्राउज़र व डेस्कटॉप ऑटोमेशन, CRM/API इंटीग्रेशन और डेटाबेस परफॉर्मेंस पर केंद्रित PHP एवं Python फुल-स्टैक डेवलपर।",
    },
    "credits_links_title": {"en": "Developer Profiles & Social Links", "hi": "डेवलपर प्रोफ़ाइल और सोशल लिंक"},
    "credits_tech_stack": {"en": "Tech Stack & Focus", "hi": "टेक्नोलॉजी और विशेषज्ञता"},
    "camp_all_runs": {"en": "All Campaigns", "hi": "सभी अभियान"},
    "camp_search_placeholder": {"en": "Search number, message, or image...", "hi": "नंबर, संदेश या इमेज खोजें..."},
    "camp_filter_all": {"en": "All", "hi": "सभी"},
    "camp_filter_double_tick": {"en": "Double Tick", "hi": "डबल टिक (✓✓)"},
    "camp_filter_single_tick": {"en": "Single Tick", "hi": "सिंगल टिक (✓)"},
    "camp_filter_sent": {"en": "Sent", "hi": "भेजा गया"},
    "camp_filter_error": {"en": "Error", "hi": "त्रुटि"},
    "camp_col_time": {"en": "Time", "hi": "समय"},
    "camp_col_number": {"en": "Number", "hi": "नंबर"},
    "camp_col_message": {"en": "Message", "hi": "संदेश"},
    "camp_col_image": {"en": "Image", "hi": "इमेज"},
    "camp_col_status": {"en": "Status", "hi": "स्थिति"},
    "camp_export_csv": {"en": "Export CSV", "hi": "CSV एक्सपोर्ट"},
    "camp_clear_history": {"en": "Clear History", "hi": "इतिहास साफ़ करें"},
    "camp_confirm_clear": {
        "en": "Clear all stored campaign message history?",
        "hi": "क्या सभी सहेजे गए अभियान संदेशों का इतिहास हटाएं?",
    },
    "camp_detail_title": {"en": "Message Details", "hi": "संदेश विवरण"},
    "camp_detail_empty": {
        "en": "Select any row above to view full message text, image preview, and delivery details.",
        "hi": "पूरा संदेश, इमेज प्रीव्यू और डिलीवरी विवरण देखने के लिए ऊपर किसी पंक्ति को चुनें।",
    },
    "all_batches": {"en": "All Batches (Saved Contacts)", "hi": "सभी बैच (सहेजे गए संपर्क)"},
    "batch_label": {"en": "Batch", "hi": "बैच"},
    "batch_name_label": {"en": "Batch Name (Optional)", "hi": "बैच नाम (वैकल्पिक)"},
    "batch_name_placeholder": {
        "en": "e.g. Mumbai Leads (leave blank for file name / timestamp)",
        "hi": "उदा. मुंबई लीड्स (फ़ाइल नाम/समय के लिए खाली छोड़ें)",
    },
    "import_name_optional_hint": {
        "en": "CSV, XLS, XLSX  •  Phone required, Guest Name optional",
        "hi": "CSV, XLS, XLSX  •  फ़ोन आवश्यक, अतिथि नाम वैकल्पिक",
    },
    "col_select": {"en": "☑", "hi": "☑"},
    "col_name": {"en": "Name", "hi": "नाम"},
    "col_batch": {"en": "Batch", "hi": "बैच"},
    "col_whatsapp": {"en": "WhatsApp", "hi": "WhatsApp"},
    "col_status": {"en": "Status", "hi": "स्थिति"},
    "select_all_visible": {"en": "Select All", "hi": "सभी चुनें"},
    "deselect_all_visible": {"en": "Deselect All", "hi": "चयन हटाएं"},
    "select_wa_available": {"en": "Select WA Available", "hi": "WA उपलब्ध चुनें"},
    "delete_batch": {"en": "Delete Batch", "hi": "बैच हटाएं"},
    "confirm_delete_batch": {
        "en": "Delete the selected batch and all its contacts?",
        "hi": "क्या चयनित बैच और उसके सभी संपर्क हटाएं?",
    },
    "no_selected_contacts": {
        "en": "Please select at least one contact checkbox to run.",
        "hi": "चलाने के लिए कृपया कम से कम एक संपर्क चेकबॉक्स चुनें।",
    },
    "filter_available": {"en": "On WA", "hi": "WA पर"},
    "filter_selected": {"en": "Checked", "hi": "चयनित"},
    "search_contacts_placeholder": {
        "en": "Search number, name, or batch...",
        "hi": "नंबर, नाम या बैच खोजें...",
    },
    "wa_available": {"en": "Available", "hi": "उपलब्ध"},
    "wa_not_available": {"en": "Not on WA", "hi": "WA पर नहीं"},
    "wa_unknown": {"en": "Unknown", "hi": "अज्ञात"},
}


class Translator:
    def __init__(self, json_path: str = None):
        from src.app_paths import get_resource_path
        resolved_path = json_path or get_resource_path("src", "lang", "translations.json")
        self.languages = ["en", "hi"]
        self.data = {}
        if os.path.exists(resolved_path):
            with open(resolved_path, "r", encoding="utf8") as f:
                raw = json.load(f)
                loaded_langs = [code for code in raw.get("languages", ["en", "hi"]) if code in ("en", "hi")]
                self.languages = loaded_langs or ["en", "hi"]
                self.data = raw.get("translatables", {})
        self.current_lang = "en"

    def set_lang(self, lang: str):
        if lang in self.languages:
            self.current_lang = lang

    def t(self, key: str, default: str = "") -> str:
        if key in EXTRA_STRINGS:
            return EXTRA_STRINGS[key].get(self.current_lang, EXTRA_STRINGS[key].get("en", default or key))
        if key in self.data:
            return self.data[key].get(self.current_lang, self.data[key].get("en", default or key))
        return default or key
