from PyQt5.QtCore import pyqtSignal, QThread
from selenium import webdriver
import json
import os
import platform
import re
import time
import random
import sys
from datetime import datetime
import pyperclip
import subprocess
from selenium.common.exceptions import WebDriverException
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
if platform.system() == 'Windows':
    from subprocess import CREATE_NO_WINDOW
else:
    CREATE_NO_WINDOW = 0
import chromedriver_autoinstaller
from appLog import log
from src.app_paths import get_temp_path


def _bundled_chrome_paths():
    """Return the portable Chrome and matching driver shipped with the Windows build."""
    if platform.system() != "Windows":
        return None, None
    if getattr(sys, "frozen", False):
        app_dir = os.path.dirname(os.path.abspath(sys.executable))
    else:
        app_dir = os.path.dirname(os.path.abspath(__file__))
    runtime_dir = os.path.join(app_dir, "runtime")
    chrome = os.path.join(runtime_dir, "chrome-win64", "chrome.exe")
    driver = os.path.join(runtime_dir, "chromedriver-win64", "chromedriver.exe")
    if os.path.isfile(chrome) and os.path.isfile(driver):
        return chrome, driver
    return None, None


_BUNDLED_CHROME, _BUNDLED_CHROMEDRIVER = _bundled_chrome_paths()


try:
    if not _BUNDLED_CHROMEDRIVER:
        log.info("No bundled ChromeDriver found; preparing Selenium ChromeDriver")
        _cd_dir = get_temp_path("chromedriver")
        os.makedirs(_cd_dir, exist_ok=True)
        chromedriver_autoinstaller.install(path=_cd_dir)
except:
    log.exception("")
CHROME = 1
FIREFOX = 2


class Web(QThread):
    __URL = 'https://web.whatsapp.com/'
    driverNum = 0
    lcdNumber_reviewed = pyqtSignal(int)
    lcdNumber_nwa = pyqtSignal(int)
    lcdNumber_wa = pyqtSignal(int)
    LogBox = pyqtSignal(str)
    wa = pyqtSignal(str)
    nwa = pyqtSignal(str)
    EndWork = pyqtSignal(str)
    paused_changed = pyqtSignal(bool)
    status_changed = pyqtSignal(str)
    message_logged = pyqtSignal(dict)
    contact_info = pyqtSignal(str, str, str)
    error_occurred = pyqtSignal(str)

    def __init__(self, parent=None, counter_start=0, step='A', numList=None, sleepMin=3, sleepMax=6, text='', path='',
                 Remember=False, browser=1):
        super(Web, self).__init__(parent)
        self.counter_start = counter_start
        self.Numbers = numList or []
        self.step = step
        self.sleepMin = sleepMin
        self.sleepMax = sleepMax
        self.text = text
        self.path = path
        self.remember = Remember
        self.isRunning = True
        self._paused = False
        self._cache_dir = get_temp_path("cache")
        os.makedirs(self._cache_dir, exist_ok=True)
        # Save Session Section
        self.__platform = platform.system().lower()
        if self.__platform not in ('windows', 'linux', 'darwin'):
            raise OSError('Only Windows, macOS, and Linux are supported for now.')

        self.__browser_choice = 0
        self.__browser_options = None
        self.__browser_user_dir = None
        self.__driver = None
        self.service = Service()
        if _BUNDLED_CHROMEDRIVER:
            self.service = Service(executable_path=_BUNDLED_CHROMEDRIVER)
        if self.__platform == 'windows':
            self.service.creation_flags = CREATE_NO_WINDOW
        if browser == 1:
            self.set_browser(CHROME)
        elif browser == 2:
            self.set_browser(FIREFOX)

        self.__init_browser()

    def pause(self):
        if self.isRunning and not self._paused:
            self._paused = True
            self.paused_changed.emit(True)
            self.status_changed.emit('paused')
            self.LogBox.emit("⏸ Campaign paused")

    def resume(self):
        if self.isRunning and self._paused:
            self._paused = False
            self.paused_changed.emit(False)
            self.status_changed.emit('running')
            self.LogBox.emit("▶ Campaign resumed")

    def toggle_pause(self):
        if self._paused:
            self.resume()
        else:
            self.pause()

    def _wait_if_paused(self):
        while self._paused and self.isRunning:
            time.sleep(0.2)
        return self.isRunning

    def _interruptible_sleep(self, seconds):
        end = time.time() + max(0, seconds)
        while self.isRunning and time.time() < end:
            if self._paused:
                remaining = end - time.time()
                while self._paused and self.isRunning:
                    time.sleep(0.2)
                end = time.time() + max(0, remaining)
            time.sleep(min(0.2, max(0, end - time.time())))
        return self.isRunning

    def driverBk(self):
        option = webdriver.ChromeOptions()
        option.add_argument("--disable-notifications")
        if _BUNDLED_CHROME:
            option.binary_location = _BUNDLED_CHROME
        if self.remember:
            profile_dir = os.path.abspath(get_temp_path("chrome_profile"))
            os.makedirs(profile_dir, exist_ok=True)
            for lock_name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
                lock_path = os.path.join(profile_dir, lock_name)
                if os.path.islink(lock_path) or os.path.exists(lock_path):
                    try:
                        os.remove(lock_path)
                    except OSError:
                        pass
            option.add_argument(f"--user-data-dir={profile_dir}")
        try:
            try:
                self.__driver = webdriver.Chrome(options=option, service=self.service)
                log.debug("webDriver")
            except:
                log.exception("error remeber")
                self.__driver = webdriver.Chrome(service=self.service)
        except Exception as exc:
            log.exception("Chrome startup failed")
            raise RuntimeError(
                "Could not launch Chrome. "
                + ("The bundled Chrome/ChromeDriver files may be missing or blocked." if _BUNDLED_CHROME else "Install Google Chrome or rebuild with the bundled browser.")
            ) from exc
        try:
            self.__driver.set_window_position(0, 0)
            self.__driver.set_window_size(1080, 840)
        except:
            pass

    def is_logged_in(self):
        script = """
        var loggedInSelectors = [
            '#pane-side',
            '[data-testid="chat-list"]',
            '[data-testid="chatlist-header"]',
            '[aria-label="Chat list"]',
            'div[contenteditable="true"][data-tab="3"]',
            '*[data-icon="new-chat-outline"]',
            '*[data-icon="new-chat"]',
            '*[data-icon="chat"]',
            '*[data-icon="chats-filled"]',
            '*[data-icon="chats-outline"]'
        ];
        for (var i = 0; i < loggedInSelectors.length; i++) {
            if (document.querySelector(loggedInSelectors[i]) !== null) {
                return true;
            }
        }
        return false;
        """
        return bool(self.__driver.execute_script(script))

    def copyToClipboard(self, text):
        try:  # Copy Text To clipboard
            try:
                subprocess.run("pbcopy", universal_newlines=True, input=text)
            except Exception:
                pyperclip.copy(text)
        except Exception:
            subprocess.run("pbcopy", universal_newlines=True, input=text)
        finally:
            pyperclip.copy(text)

    def find_message_input(self):
        """Find the active chat's message composer inside #main (never the sidebar search box)."""
        selectors = [
            '//div[@id="main"]//footer//div[@contenteditable="true"][@data-tab="10"]',
            '//div[@id="main"]//footer//div[@contenteditable="true"][@role="textbox"]',
            '//div[@id="main"]//footer//div[@contenteditable="true"]',
            '//div[@id="main"]//div[@aria-placeholder="Type a message"]',
            '//div[@id="main"]//div[@aria-placeholder="پیام تایپ کنید"]',
            '//div[@id="main"]//div[@aria-placeholder="Escribir un mensaje"]',
            '//div[@id="main"]//div[@aria-placeholder="Tapez un message"]',
            '//div[@id="main"]//div[@contenteditable="true"][@data-tab="10"]',
            '//div[@contenteditable="true"][@data-tab="10"]',
        ]

        for selector in selectors:
            try:
                element = WebDriverWait(self.__driver, 2).until(
                    EC.presence_of_element_located((By.XPATH, selector))
                )
                if element and element.is_displayed():
                    log.debug(f"Input field found with selector: {selector}")
                    return element
            except Exception:
                continue

        try:
            element = self.__driver.execute_script("""
                var el = document.querySelector('#main footer div[contenteditable="true"]');
                if (el) return el;
                var elements = document.querySelectorAll('#main div[contenteditable="true"]');
                for (var i = 0; i < elements.length; i++) {
                    if (elements[i].getAttribute('data-tab') === '10') return elements[i];
                }
                return null;
            """)
            if element:
                log.debug("Input field found with JavaScript")
                return element
        except Exception:
            pass

        raise Exception("Could not find message input field")

    def _type_text_into_element(self, element, text: str):
        if not text:
            return
        element.click()
        time.sleep(0.2)
        all_bmp = all(ord(ch) <= 0xFFFF for ch in text)
        if all_bmp:
            lines = text.split('\n')
            for idx, line in enumerate(lines):
                if line:
                    element.send_keys(line)
                if idx < len(lines) - 1:
                    element.send_keys(Keys.SHIFT, Keys.RETURN)
            return

        # Non-BMP characters (e.g. emojis): dispatch JS paste event first, then fallback to OS clipboard
        try:
            pasted = self.__driver.execute_script("""
                var el = arguments[0];
                var txt = arguments[1];
                el.focus();
                var dt = new DataTransfer();
                dt.setData('text/plain', txt);
                var ev = new ClipboardEvent('paste', {
                    clipboardData: dt,
                    bubbles: true,
                    cancelable: true
                });
                return el.dispatchEvent(ev);
            """, element, text)
            if pasted:
                time.sleep(0.3)
                current = (element.text or "").strip()
                if current:
                    return
        except Exception:
            pass

        self.copyToClipboard(text)
        paste_key = Keys.COMMAND if self.__platform == 'darwin' else Keys.CONTROL
        element.send_keys(paste_key, 'v')

    def _click_send_button_or_enter(self, element):
        try:
            element.send_keys(Keys.RETURN)
        except Exception:
            try:
                element.send_keys(Keys.ENTER)
            except Exception:
                pass
        time.sleep(0.3)
        # Fallback: click Send button if still visible in #main footer
        try:
            send_btns = self.__driver.find_elements(
                By.XPATH,
                '//div[@id="main"]//footer//button[@aria-label="Send"] | '
                '//div[@id="main"]//footer//span[@data-icon="send"]/ancestor::button | '
                '//div[@id="main"]//footer//span[@data-icon="wds-ic-send-filled"]/ancestor::button',
            )
            for btn in send_btns:
                if btn.is_displayed():
                    btn.click()
                    break
        except Exception:
            pass

    def _find_attach_button(self):
        selectors = [
            '//div[@id="main"]//footer//button[@aria-label="Attach"]',
            '//div[@id="main"]//footer//div[@title="Attach"]',
            '//div[@id="main"]//footer//span[@data-icon="plus-rounded"]/ancestor::button',
            '//div[@id="main"]//footer//span[@data-icon="plus-rounded"]',
            '//div[@id="main"]//footer//span[@data-icon="plus"]/ancestor::button',
            '//div[@id="main"]//footer//span[@data-icon="plus"]',
            '//div[@id="main"]//footer//span[@data-icon="attach-menu-plus"]',
            '//span[@data-icon="plus-rounded"]',
            '//span[@data-icon="plus"]',
            '//span[@data-icon="clip"]',
        ]
        for sel in selectors:
            try:
                el = WebDriverWait(self.__driver, 2).until(
                    EC.element_to_be_clickable((By.XPATH, sel))
                )
                if el and el.is_displayed():
                    return el
            except Exception:
                continue
        raise Exception("Could not find attach button")

    def _find_media_file_input(self):
        selectors = [
            '//input[@type="file" and contains(@accept, "image") and contains(@accept, "video")]',
            '//input[@accept="image/*,video/mp4,video/3gpp,video/quicktime"]',
            '//input[@type="file" and contains(@accept, "image")]',
            '//input[@type="file"]',
        ]
        for sel in selectors:
            try:
                inputs = self.__driver.find_elements(By.XPATH, sel)
                for inp in inputs:
                    return inp
            except Exception:
                continue
        raise Exception("Could not find media file input")

    def _upload_media_via_attach(self, abs_path: str):
        """Open Attach -> Photos & videos (intercepting native OS picker) and upload file."""
        attach_btn = self._find_attach_button()
        attach_btn.click()
        if not self._interruptible_sleep(0.9):
            return False

        captured_input = None
        try:
            self.__driver.execute_script("""
                window.__waOrigInputClick = HTMLInputElement.prototype.click;
                window.__waCapturedFileInput = null;
                HTMLInputElement.prototype.click = function() {
                    if (this && this.type === 'file') {
                        window.__waCapturedFileInput = this;
                        return;
                    }
                    return window.__waOrigInputClick.apply(this, arguments);
                };
            """)
            menu_selectors = [
                '//button[@role="menuitem" and @aria-label="Photos & videos"]',
                '//button[@role="menuitem" and contains(@aria-label, "Photos")]',
                '//li[@role="menuitem"]//*[contains(text(), "Photos")]/ancestor::li',
                '//*[@role="menuitem"][.//title[text()="ic-filter-filled"]]',
            ]
            for sel in menu_selectors:
                try:
                    items = self.__driver.find_elements(By.XPATH, sel)
                    clicked = False
                    for item in items:
                        if item.is_displayed():
                            item.click()
                            clicked = True
                            break
                    if clicked:
                        break
                except Exception:
                    continue
            time.sleep(0.4)
            captured_input = self.__driver.execute_script("return window.__waCapturedFileInput || null;")
        finally:
            try:
                self.__driver.execute_script("""
                    if (window.__waOrigInputClick) {
                        HTMLInputElement.prototype.click = window.__waOrigInputClick;
                        delete window.__waOrigInputClick;
                    }
                    delete window.__waCapturedFileInput;
                """)
            except Exception:
                pass

        if captured_input is not None:
            captured_input.send_keys(abs_path)
            return True

        attch = self._find_media_file_input()
        attch.send_keys(abs_path)
        return True

    def _find_media_caption_input(self, timeout_sec: float = 5.0):
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            el = self.__driver.execute_script("""
                function isVis(e) {
                    if (!e) return false;
                    var r = e.getBoundingClientRect();
                    return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
                }
                var candidates = [
                    document.querySelector('div[data-testid="media-caption-input-container"][contenteditable="true"]'),
                    document.querySelector('div[data-testid="media-caption-input-container"] div[contenteditable="true"]'),
                    document.querySelector('div[contenteditable="true"][aria-label="Add a caption"]'),
                    document.querySelector('div[contenteditable="true"][aria-placeholder="Add a caption"]')
                ];
                for (var i = 0; i < candidates.length; i++) {
                    if (isVis(candidates[i])) return candidates[i];
                }
                var boxes = document.querySelectorAll('div[contenteditable="true"][role="textbox"]');
                for (var j = boxes.length - 1; j >= 0; j--) {
                    var b = boxes[j];
                    if (!b.closest('#side') && !b.closest('#main footer') && isVis(b)) {
                        return b;
                    }
                }
                return null;
            """)
            if el is not None:
                return el
            if not self._interruptible_sleep(0.3):
                return None
        return None

    def _find_media_send_button(self):
        return self.__driver.execute_script("""
            function isVis(e) {
                if (!e) return false;
                var r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
            }
            var btns = document.querySelectorAll('button, div[role="button"]');
            for (var i = btns.length - 1; i >= 0; i--) {
                var b = btns[i];
                if (b.closest('#side') || b.closest('#main footer')) continue;
                if (!isVis(b)) continue;
                if (b.disabled || b.getAttribute('aria-disabled') === 'true') continue;

                var aria = (b.getAttribute('aria-label') || '').trim().toLowerCase();
                var tid = (b.getAttribute('data-testid') || '').trim().toLowerCase();
                if (aria === 'send' || aria.indexOf('send ') === 0 || tid === 'send') {
                    return b;
                }
                if (b.querySelector('[data-icon="send"], [data-icon="wds-ic-send-filled"]')) {
                    return b;
                }
                var titles = b.querySelectorAll('svg title');
                for (var j = 0; j < titles.length; j++) {
                    var tt = (titles[j].textContent || '').trim().toLowerCase();
                    if (tt === 'ic-send-filled' || tt === 'wds-ic-send-filled' || tt === 'send') {
                        return b;
                    }
                }
            }
            return null;
        """)

    def _submit_media_send(self, caption_el=None):
        deadline = time.time() + 6.0
        btn = None
        while time.time() < deadline:
            btn = self._find_media_send_button()
            if btn is not None:
                break
            if not self._interruptible_sleep(0.3):
                return

        if btn is not None:
            try:
                btn.click()
            except Exception:
                self.__driver.execute_script("arguments[0].click();", btn)
        elif caption_el is not None:
            try:
                caption_el.send_keys(Keys.RETURN)
            except Exception:
                caption_el.send_keys(Keys.ENTER)
        else:
            raise Exception("Could not find media Send button")

        # Verify media preview closes after clicking Send
        close_deadline = time.time() + 6.0
        while time.time() < close_deadline:
            still_open = self._find_media_send_button() is not None
            if not still_open:
                return
            if not self._interruptible_sleep(0.3):
                return
        raise Exception("Media preview remained open after clicking Send")

    def _snapshot_last_outgoing(self):
        try:
            return self.__driver.execute_script("""
                var outs = document.querySelectorAll('#main div.message-out');
                var count = outs.length;
                var lastId = '';
                if (count > 0) {
                    var last = outs[count - 1];
                    var row = last.closest('[data-id]') || last.querySelector('[data-id]');
                    lastId = (row && row.getAttribute('data-id')) || (last.innerText || '').slice(-40);
                }
                return {count: count, lastId: lastId};
            """) or {"count": 0, "lastId": ""}
        except Exception:
            return {"count": 0, "lastId": ""}

    def _detect_outgoing_delivery_status(self, prev_snapshot=None, timeout_sec: float = 3.0) -> str:
        prev_count = int((prev_snapshot or {}).get("count", 0))
        prev_id = str((prev_snapshot or {}).get("lastId", ""))
        deadline = time.time() + timeout_sec
        best_status = "sent"
        single_tick_seen_at = None

        while self.isRunning and time.time() < deadline:
            try:
                info = self.__driver.execute_script("""
                    var outs = document.querySelectorAll('#main div.message-out');
                    var count = outs.length;
                    if (count === 0) return {changed: false, status: 'sent'};
                    var last = outs[count - 1];
                    var row = last.closest('[data-id]') || last.querySelector('[data-id]');
                    var lastId = (row && row.getAttribute('data-id')) || (last.innerText || '').slice(-40);
                    var changed = (count > arguments[0]) || (lastId && lastId !== arguments[1]);
                    if (!changed) return {changed: false, status: 'sent'};

                    var tokens = [];
                    var icons = last.querySelectorAll('[data-icon], [aria-label], svg title');
                    for (var i = 0; i < icons.length; i++) {
                        var el = icons[i];
                        var di = (el.getAttribute && el.getAttribute('data-icon')) || '';
                        var al = (el.getAttribute && el.getAttribute('aria-label')) || '';
                        var tc = el.tagName && el.tagName.toLowerCase() === 'title' ? (el.textContent || '') : '';
                        if (di) tokens.push(di.toLowerCase());
                        if (al) tokens.push(al.toLowerCase());
                        if (tc) tokens.push(tc.toLowerCase());
                    }
                    var joined = tokens.join(' | ');
                    if (joined.indexOf('error') !== -1 || joined.indexOf('failed') !== -1) {
                        return {changed: true, status: 'error'};
                    }
                    if (joined.indexOf('dblcheck') !== -1 || joined.indexOf('delivered') !== -1 || joined.indexOf('read') !== -1) {
                        return {changed: true, status: 'double_tick'};
                    }
                    if (joined.indexOf('msg-check') !== -1 || joined.indexOf('ic-check') !== -1 || joined.indexOf('status-check') !== -1 || /\\bsent\\b/.test(joined)) {
                        return {changed: true, status: 'single_tick'};
                    }
                    if (joined.indexOf('msg-time') !== -1 || joined.indexOf('schedule') !== -1 || joined.indexOf('pending') !== -1) {
                        return {changed: true, status: 'pending'};
                    }
                    return {changed: true, status: 'sent'};
                """, prev_count, prev_id) or {}
            except Exception:
                break

            if info.get("changed"):
                st = info.get("status", "sent")
                if st in ("double_tick", "error"):
                    return st
                if st == "single_tick":
                    best_status = "single_tick"
                    if single_tick_seen_at is None:
                        single_tick_seen_at = time.time()
                    elif (time.time() - single_tick_seen_at) >= 1.2:
                        return "single_tick"
                elif st == "sent" and best_status not in ("single_tick", "double_tick"):
                    best_status = "sent"
            if not self._interruptible_sleep(0.35):
                break

        return best_status

    def _emit_message_log(self, num: str, mode: str, status: str, detail: str = ""):
        self.message_logged.emit(
            {
                "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "number": str(num),
                "mode": mode,
                "message_text": self.text or "",
                "image_path": self.path if mode == "Image" else "",
                "status": status,
                "detail": detail,
            }
        )

    def _open_session_and_wait_login(self):
        self.status_changed.emit('initializing')
        if self.remember:
            log.debug("remember")
            cacheList = os.listdir(self._cache_dir) if os.path.isdir(self._cache_dir) else []
            if len(cacheList) != 0:
                self.access_by_file(os.path.join(self._cache_dir, cacheList[0]))
                log.debug('recover')
            else:
                self.driverBk()
                self.__driver.get(self.__URL)
        else:
            log.debug("! remember !")
            self.driverBk()
            self.__driver.get(self.__URL)

        self.status_changed.emit('waiting_login')
        while self.isRunning:
            log.debug("Login Check")
            if not self._interruptible_sleep(1):
                return False
            try:
                if self.is_logged_in():
                    log.debug("login")
                    self.LogBox.emit("Login Success")
                    self.status_changed.emit('running')
                    return True
            except Exception:
                if not self.isRunning:
                    return False
        return False

    def _dismiss_whatsapp_modal(self):
        try:
            self.__driver.execute_script("""
                var dialogs = document.querySelectorAll('[data-animate-modal-popup="true"], div[role="dialog"], [data-testid="popup-contents"]');
                for (var i = 0; i < dialogs.length; i++) {
                    var btn = dialogs[i].querySelector('[data-testid="popup-controls-ok"], button');
                    if (btn) { btn.click(); }
                }
            """)
        except Exception:
            pass

    def _inspect_chat_state(self):
        return self.__driver.execute_script("""
            var dialog = document.querySelector('[data-animate-modal-popup="true"], div[role="dialog"], [data-testid="popup-contents"]');
            var dialogText = dialog ? (dialog.innerText || dialog.textContent || '') : '';
            var hasConfirmOk = false;
            var buttonTexts = [];
            if (dialog) {
                var testIdOk = dialog.querySelector('[data-testid="popup-controls-ok"]');
                if (testIdOk) {
                    hasConfirmOk = true;
                }
                var btns = dialog.querySelectorAll('button');
                for (var i = 0; i < btns.length; i++) {
                    var bt = (btns[i].innerText || btns[i].textContent || '').trim().toLowerCase();
                    if (bt) { buttonTexts.push(bt); }
                    if (bt === 'ok' || bt === 'باشه') {
                        hasConfirmOk = true;
                    }
                }
            }
            var mainInput = document.querySelector('#main footer div[contenteditable="true"], #main div[contenteditable="true"][data-tab="10"], div[contenteditable="true"][data-tab="10"]');
            var mainEl = document.querySelector('#main');
            var headerEl = document.querySelector('#main header');
            var headerText = headerEl ? (headerEl.innerText || headerEl.textContent || '') : '';
            var bodyText = document.body ? (document.body.innerText || '') : '';
            return {
                url: window.location.href || '',
                dialogText: dialogText,
                hasConfirmOk: hasConfirmOk,
                buttonTexts: buttonTexts,
                hasMain: mainEl !== null,
                headerText: headerText,
                hasInput: mainInput !== null,
                bodyText: bodyText.slice(0, 4000)
            };
        """)

    def _trigger_wa_link(self, num: str):
        self.__driver.execute_script("""
            var num = arguments[0];
            var container = document.querySelector('#app') || document.body || document.head;
            var link = document.getElementById('wa_bulk_nav_link');
            if (!link) {
                link = document.createElement('a');
                link.id = 'wa_bulk_nav_link';
                link.textContent = 'nav';
                link.style.position = 'fixed';
                link.style.left = '-9999px';
                link.style.top = '-9999px';
                container.appendChild(link);
            }
            link.setAttribute('href', 'https://wa.me/' + num);
            link.click();
        """, str(num))

    def _poll_chat_open_result(self, num: str, prev_header: str = "", require_change: bool = False, timeout_sec: float = 20.0):
        invalid_phrases = (
            "phone number shared via url is invalid",
            "number shared via url is invalid",
            "isn't on whatsapp",
            "is not on whatsapp",
            "not on whatsapp",
            "invalid phone number",
            "نامعتبر",
        )
        loading_phrases = (
            "starting chat",
            "starting a chat",
            "loading",
            "connecting",
            "opening",
            "در حال شروع",
            "در حال بارگذاری",
        )

        if not self._interruptible_sleep(1.5):
            return None

        deadline = time.time() + timeout_sec
        saw_dialog_or_change = not require_change
        saw_main_without_dialog = 0
        start_ts = time.time()

        while self.isRunning and time.time() < deadline:
            if not self._wait_if_paused():
                return None

            handles = self.__driver.window_handles
            if len(handles) > 1:
                main_handle = handles[0]
                for h in handles[1:]:
                    try:
                        self.__driver.switch_to.window(h)
                        self.__driver.close()
                    except Exception:
                        pass
                self.__driver.switch_to.window(main_handle)
                return "needs_direct_url"

            state = self._inspect_chat_state() or {}
            current_url = (state.get("url") or "").lower()
            if "web.whatsapp.com" not in current_url:
                return "needs_direct_url"

            dialog_text = (state.get("dialogText") or "").strip()
            dialog_lower = dialog_text.lower()
            body_lower = (state.get("bodyText") or "").lower()
            has_confirm_ok = bool(state.get("hasConfirmOk"))
            has_input = bool(state.get("hasInput"))
            header_text = (state.get("headerText") or "").strip()

            if dialog_text or (prev_header and header_text != prev_header):
                saw_dialog_or_change = True

            # 1. Explicit invalid message in dialog (or on page when no chat composer is open)
            if any(p in dialog_lower for p in invalid_phrases) or (
                not has_input and "phone number shared via url is invalid" in body_lower
            ):
                self._dismiss_whatsapp_modal()
                return False

            # 2. Loading dialog (e.g. "Starting chat" with a Cancel/Close button) — always wait!
            if dialog_text and any(lp in dialog_lower for lp in loading_phrases):
                saw_main_without_dialog = 0
                if not self._interruptible_sleep(0.5):
                    return None
                continue

            # 3. Non-loading modal with explicit OK confirmation (handles localized invalid dialogs)
            if dialog_text and has_confirm_ok:
                self._dismiss_whatsapp_modal()
                return False

            if require_change and not saw_dialog_or_change and (time.time() - start_ts) >= 2.5:
                return "needs_direct_url"

            if has_input and saw_dialog_or_change and not dialog_text:
                saw_main_without_dialog += 1
                if saw_main_without_dialog >= 2:
                    return True
            else:
                saw_main_without_dialog = 0

            if not self._interruptible_sleep(0.5):
                return None

        return False

    def _open_chat_and_check_valid(self, num: str) -> bool:
        self._dismiss_whatsapp_modal()
        before_state = self._inspect_chat_state() or {}
        prev_header = (before_state.get("headerText") or "").strip()
        had_main = bool(before_state.get("hasMain"))

        self._trigger_wa_link(num)
        res = self._poll_chat_open_result(
            num,
            prev_header=prev_header,
            require_change=had_main,
            timeout_sec=20.0,
        )
        if res == "needs_direct_url":
            self.__driver.get(f"https://web.whatsapp.com/send?phone={num}")
            res = self._poll_chat_open_result(
                num,
                prev_header="",
                require_change=False,
                timeout_sec=28.0,
            )
        if res is None:
            return False
        return bool(res)

    @staticmethod
    def _is_valid_contact_name(raw_name: str, num: str = "") -> str:
        text = re.sub(r"\s+", " ", str(raw_name or "")).strip()
        if not text:
            return ""
        low = text.lower()
        ignored_exact = {
            "whatsapp",
            "online",
            "typing...",
            "typing…",
            "recording audio...",
            "recording audio…",
            "business account",
            "official business account",
            "click here for contact info",
            "click here for group info",
            "tap here for contact info",
            "contact info",
            "profile details",
            "search",
            "menu",
            "video call",
            "voice call",
            "get the app",
        }
        if low in ignored_exact:
            return ""
        ignored_prefixes = (
            "last seen ",
            "click here for ",
            "tap here for ",
            "typing",
            "recording",
        )
        if any(low.startswith(pref) for pref in ignored_prefixes):
            return ""

        digits_only = re.sub(r"[^\d]", "", text)
        target_digits = re.sub(r"[^\d]", "", str(num or ""))
        if digits_only and target_digits and (
            digits_only == target_digits
            or digits_only.endswith(target_digits[-10:])
            or target_digits.endswith(digits_only[-10:])
        ):
            return ""
        if re.fullmatch(r"[\d\s+\-().]+", text) and len(digits_only) >= 6:
            return ""

        return text[:100].strip()

    def _extract_chat_contact_name(self, num: str) -> str:
        try:
            candidates = self.__driver.execute_script("""
                var header = document.querySelector('#main header');
                if (!header) return [];
                var out = [];
                var sels = [
                    '[data-testid="conversation-info-header-chat-title"]',
                    'span[title]',
                    'h2',
                    'span[dir="auto"]'
                ];
                for (var s = 0; s < sels.length; s++) {
                    var els = header.querySelectorAll(sels[s]);
                    for (var i = 0; i < els.length; i++) {
                        var el = els[i];
                        var tAttr = el.getAttribute && el.getAttribute('title');
                        if (tAttr) out.push(tAttr);
                        var txt = el.innerText || el.textContent || '';
                        if (txt) out.push(txt);
                    }
                }
                var fullText = header.innerText || header.textContent || '';
                if (fullText) {
                    var lines = fullText.split('\\n');
                    for (var k = 0; k < Math.min(lines.length, 3); k++) {
                        if (lines[k]) out.push(lines[k]);
                    }
                }
                return out;
            """) or []
        except Exception:
            return ""

        for cand in candidates:
            cleaned = self._is_valid_contact_name(cand, num)
            if cleaned:
                return cleaned
        return ""

    def ANALYZ(self):
        try:
            log.debug("analyz")
            if not self._open_session_and_wait_login():
                return
            log.debug(f"thread: {self.counter_start}")
            i = 0
            f = 0
            nf = 0
            for num in self.Numbers:
                if not self._wait_if_paused():
                    break
                logtxt = ""
                try:
                    if not self._interruptible_sleep(1.5):
                        break
                    is_valid = self._open_chat_and_check_valid(str(num))
                    if not self.isRunning:
                        break
                    if not is_valid:
                        log.debug(f"Not Found {num}")
                        nf += 1
                        self.lcdNumber_nwa.emit(nf)
                        logtxt = f"Number::{num} => Invalid / Not on WhatsApp"
                        self.nwa.emit(f"{num}")
                        self.contact_info.emit(str(num), "not_available", "")
                    else:
                        log.debug(f"find {num}")
                        fetched_name = self._extract_chat_contact_name(str(num))
                        self.contact_info.emit(str(num), "available", fetched_name)
                        f += 1
                        self.lcdNumber_wa.emit(f)
                        logtxt = (
                            f"Number::{num} ({fetched_name}) => Valid (WhatsApp Found)"
                            if fetched_name
                            else f"Number::{num} => Valid (WhatsApp Found)"
                        )
                        self.wa.emit(f"{num}")
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(logtxt)
                except Exception:
                    if not self.isRunning:
                        break
                    nf += 1
                    self.lcdNumber_nwa.emit(nf)
                    self.nwa.emit(f"{num}")
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(f"Number::{num} Error !")
                    continue
            if self.isRunning:
                self._interruptible_sleep(1)
                log.debug("end")
                self.status_changed.emit('completed')
                self.EndWork.emit("-- analysis completed --")
                self.stop()
        except Exception as exc:
            log.exception("Analyz ->:")
            self.error_occurred.emit(f"Could not start or complete the browser task.\n\n{exc}")
            if self.isRunning:
                self.status_changed.emit('stopped')
                self.EndWork.emit("-- analysis stopped due to error --")
                self.stop()

    def SendTEXT(self):
        try:
            log.debug("sent text")
            if not self._open_session_and_wait_login():
                return
            i = 0
            f = 0
            nf = 0
            from random import randint
            log.debug(self.Numbers)
            for num in self.Numbers:
                if not self._wait_if_paused():
                    break
                logtxt = ""
                try:
                    if not self._interruptible_sleep(1.5):
                        break
                    is_valid = self._open_chat_and_check_valid(str(num))
                    if not self.isRunning:
                        break
                    if not is_valid:
                        log.debug(f"Not Found {num}")
                        nf += 1
                        self.lcdNumber_nwa.emit(nf)
                        logtxt = f"Number::{num} => Invalid / No Send!"
                        self.nwa.emit(f"{num}")
                        self.contact_info.emit(str(num), "not_available", "")
                        self._emit_message_log(num, "Text", "error", "Invalid / Not on WhatsApp")
                    else:
                        log.debug(f"find {num}")
                        fetched_name = self._extract_chat_contact_name(str(num))
                        self.contact_info.emit(str(num), "available", fetched_name)
                        prev_out = self._snapshot_last_outgoing()
                        textBox = self.find_message_input()
                        if not self._interruptible_sleep(0.4):
                            break
                        self._type_text_into_element(textBox, self.text)
                        if not self._interruptible_sleep(0.5):
                            break
                        self._click_send_button_or_enter(textBox)
                        delivery_status = self._detect_outgoing_delivery_status(prev_out, timeout_sec=3.0)
                        if not self.isRunning:
                            break
                        if delivery_status == "error":
                            nf += 1
                            self.lcdNumber_nwa.emit(nf)
                            logtxt = f"Number::{num} => Error"
                            self.nwa.emit(f"{num}")
                            self._emit_message_log(num, "Text", "error", "Message delivery error")
                        else:
                            f += 1
                            self.lcdNumber_wa.emit(f)
                            logtxt = f"Number::{num} => {delivery_status}"
                            self.wa.emit(f"{num}")
                            self._emit_message_log(num, "Text", delivery_status, "")
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(logtxt)
                    if not self._interruptible_sleep(randint(self.sleepMin, self.sleepMax)):
                        break
                except Exception as exc:
                    if not self.isRunning:
                        break
                    nf += 1
                    self.lcdNumber_nwa.emit(nf)
                    self.nwa.emit(f"{num}")
                    self._emit_message_log(num, "Text", "error", str(exc)[:200])
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(f"Error To Number = {num}")
                    continue
            if self.isRunning:
                log.debug("end msg")
                self.status_changed.emit('completed')
                self.EndWork.emit("-- Send Message completed --")
                self.stop()
        except Exception as exc:
            log.exception("SendTEXT ->:")
            self.error_occurred.emit(f"Could not start or complete the browser task.\n\n{exc}")
            if self.isRunning:
                self.status_changed.emit('stopped')
                self.EndWork.emit("-- Send Message stopped due to error --")
                self.stop()

    def SendIMG(self):
        try:
            log.debug("sent img")
            if not self._open_session_and_wait_login():
                return
            i = 0
            f = 0
            nf = 0
            from random import randint
            log.debug(self.Numbers)
            for num in self.Numbers:
                if not self._wait_if_paused():
                    break
                logtxt = ""
                try:
                    if not self._interruptible_sleep(1.5):
                        break
                    is_valid = self._open_chat_and_check_valid(str(num))
                    if not self.isRunning:
                        break
                    if not is_valid:
                        log.debug(f"Not Found {num}")
                        nf += 1
                        self.lcdNumber_nwa.emit(nf)
                        logtxt = f"Number::{num} => Invalid / No Send"
                        self.nwa.emit(f"{num}")
                        self.contact_info.emit(str(num), "not_available", "")
                        self._emit_message_log(num, "Image", "error", "Invalid / Not on WhatsApp")
                    else:
                        log.debug(f"find {num}")
                        fetched_name = self._extract_chat_contact_name(str(num))
                        self.contact_info.emit(str(num), "available", fetched_name)
                        prev_out = self._snapshot_last_outgoing()
                        if not self._upload_media_via_attach(os.path.abspath(self.path)):
                            break
                        if not self._interruptible_sleep(1.5):
                            break
                        caption = None
                        if self.text.strip() != '':
                            caption = self._find_media_caption_input(timeout_sec=6.0)
                            if caption is not None:
                                self._type_text_into_element(caption, self.text)
                                if not self._interruptible_sleep(0.5):
                                    break
                        self._submit_media_send(caption)
                        delivery_status = self._detect_outgoing_delivery_status(prev_out, timeout_sec=3.5)
                        if not self.isRunning:
                            break
                        if delivery_status == "error":
                            nf += 1
                            self.lcdNumber_nwa.emit(nf)
                            logtxt = f"Number::{num} => Error"
                            self.nwa.emit(f"{num}")
                            self._emit_message_log(num, "Image", "error", "Media delivery error")
                        else:
                            f += 1
                            self.lcdNumber_wa.emit(f)
                            logtxt = f"Number::{num} => {delivery_status}"
                            self.wa.emit(f"{num}")
                            self._emit_message_log(num, "Image", delivery_status, "")
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(logtxt)
                    if not self._interruptible_sleep(randint(self.sleepMin, self.sleepMax)):
                        break
                except Exception as exc:
                    if not self.isRunning:
                        break
                    nf += 1
                    self.lcdNumber_nwa.emit(nf)
                    self.nwa.emit(f"{num}")
                    self._emit_message_log(num, "Image", "error", str(exc)[:200])
                    i += 1
                    self.lcdNumber_reviewed.emit(i)
                    self.LogBox.emit(f"Error To Number = {num}")
                    log.exception("Error sendIMG")
                    continue
            if self.isRunning:
                self.status_changed.emit('completed')
                self.EndWork.emit("-- Send Image completed --")
                self.stop()
        except Exception as exc:
            log.exception("SendIMG ->:")
            self.error_occurred.emit(f"Could not start or complete the browser task.\n\n{exc}")
            if self.isRunning:
                self.status_changed.emit('stopped')
                self.EndWork.emit("-- Send Image stopped due to error --")
                self.stop()

    def addAcc(self):
        try:
            log.debug("Add Account")
            if self.remember:
                if self.path == '':
                    cacheName = str(random.randint(1, 9999999))
                    self.path = cacheName
                self.save_profile(self.get_active_session(),
                                  os.path.join(self._cache_dir, self.path))
                log.debug('File saved.')
            log.debug("thread:", self.counter_start)
            self.EndWork.emit("-- Add Account completed --")
            self.isRunning = False
        except:
            log.exception("Add Account ->:")

    def run(self):
        try:
            if self.step == 'A':
                self.ANALYZ()
            elif self.step == 'M':
                self.SendTEXT()
            elif self.step == 'I':
                self.SendIMG()
            elif self.step == 'Add':
                self.addAcc()
        except Exception as exc:
            log.exception("Unhandled browser worker error:")
            self.error_occurred.emit(f"Unexpected browser error.\n\n{exc}")
            self.status_changed.emit('stopped')
            self.EndWork.emit("-- Browser task stopped due to an unexpected error --")
            self.stop()

    def stop(self):
        self.isRunning = False
        self._paused = False
        log.debug('stopping thread...')
        try:
            if self.__driver is not None:
                self.__driver.quit()
        except:
            pass
        # self.terminate()

    def __init_browser(self):
        if self.__browser_choice == CHROME:
            self.__browser_options = webdriver.ChromeOptions()

            if self.__platform == 'windows':
                self.__browser_user_dir = os.path.join(os.environ['USERPROFILE'],
                                                       'Appdata', 'Local', 'Google', 'Chrome', 'User Data')
            elif self.__platform == 'linux':
                self.__browser_user_dir = os.path.join(
                    os.path.expanduser('~'), '.config', 'google-chrome')
            elif self.__platform == 'darwin':
                self.__browser_user_dir = os.path.join(
                    os.path.expanduser('~'), 'Library', 'Application Support', 'Google', 'Chrome')

        elif self.__browser_choice == FIREFOX:
            self.__browser_options = webdriver.FirefoxOptions()

            if self.__platform == 'windows':
                self.__browser_user_dir = os.path.join(
                    os.environ['APPDATA'], 'Mozilla', 'Firefox', 'Profiles')
            elif self.__platform == 'linux':
                self.__browser_user_dir = os.path.join(
                    os.path.expanduser('~'), '.mozilla', 'firefox')
            elif self.__platform == 'darwin':
                self.__browser_user_dir = os.path.join(
                    os.path.expanduser('~'), 'Library', 'Application Support', 'Firefox', 'Profiles')

        self.__browser_options.headless = True
        self.__refresh_profile_list()

    def __refresh_profile_list(self):
        if self.__browser_choice == CHROME:
            self.__browser_profile_list = ['']
            if self.__browser_user_dir and os.path.isdir(self.__browser_user_dir):
                for profile_dir in os.listdir(self.__browser_user_dir):
                    if 'profile' in profile_dir.lower():
                        if profile_dir != 'System Profile':
                            self.__browser_profile_list.append(profile_dir)
        elif self.__browser_choice == FIREFOX:
            # TODO: consider reading out the profiles.ini
            self.__browser_profile_list = []
            if self.__browser_user_dir and os.path.isdir(self.__browser_user_dir):
                for profile_dir in os.listdir(self.__browser_user_dir):
                    if not profile_dir.endswith('.default'):
                        if os.path.isdir(os.path.join(self.__browser_user_dir, profile_dir)):
                            self.__browser_profile_list.append(profile_dir)

    def __get_indexed_db(self):
        self.__driver.execute_script('window.waScript = {};'
                                     'window.waScript.waSession = undefined;'
                                     'function getAllObjects() {'
                                     'window.waScript.dbName = "wawc";'
                                     'window.waScript.osName = "user";'
                                     'window.waScript.db = undefined;'
                                     'window.waScript.transaction = undefined;'
                                     'window.waScript.objectStore = undefined;'
                                     'window.waScript.getAllRequest = undefined;'
                                     'window.waScript.request = indexedDB.open(window.waScript.dbName);'
                                     'window.waScript.request.onsuccess = function(event) {'
                                     'window.waScript.db = event.target.result;'
                                     'window.waScript.transaction = window.waScript.db.transaction('
                                     'window.waScript.osName);'
                                     'window.waScript.objectStore = window.waScript.transaction.objectStore('
                                     'window.waScript.osName);'
                                     'window.waScript.getAllRequest = window.waScript.objectStore.getAll();'
                                     'window.waScript.getAllRequest.onsuccess = function(getAllEvent) {'
                                     'window.waScript.waSession = getAllEvent.target.result;'
                                     '};'
                                     '};'
                                     '}'
                                     'getAllObjects();')
        while not self.__driver.execute_script('return window.waScript.waSession != undefined;'):
            time.sleep(1)
        wa_session_list = self.__driver.execute_script(
            'return window.waScript.waSession;')
        return wa_session_list

    def __get_profile_storage(self, profile_name=None):
        self.__refresh_profile_list()

        if profile_name is not None and profile_name not in self.__browser_profile_list:
            raise ValueError(
                'The specified profile_name was not found. Make sure the name is correct.')

        if profile_name is None:
            self.__start_visible_session()
        else:
            self.__start_invisible_session(profile_name)

        indexed_db = self.__get_indexed_db()

        self.__driver.quit()

        return indexed_db

    def __start_session(self, options, profile_name=None, wait_for_login=True):
        if profile_name is None:
            if self.__browser_choice == CHROME:
                self.__driver = webdriver.Chrome(options=options, service=self.service)
                self.__driver.set_window_position(0, 0)
                self.__driver.set_window_size(670, 800)
            elif self.__browser_choice == FIREFOX:
                self.__driver = webdriver.Firefox(options=options)

            self.__driver.get(self.__URL)

            if wait_for_login:
                verified_wa_profile_list = False
                while not verified_wa_profile_list:
                    time.sleep(1)
                    verified_wa_profile_list = False
                    for object_store_obj in self.__get_indexed_db():
                        if 'WASecretBundle' in object_store_obj['key']:
                            verified_wa_profile_list = True
                            break
        else:
            if self.__browser_choice == CHROME:
                options.add_argument(
                    'user-data-dir=%s' % os.path.join(self.__browser_user_dir, profile_name))
                self.__driver = webdriver.Chrome(options=options, service=self.service)
            elif self.__browser_choice == FIREFOX:
                fire_profile = webdriver.FirefoxProfile(
                    os.path.join(self.__browser_user_dir, profile_name))
                self.__driver = webdriver.Firefox(
                    fire_profile, options=options)

            self.__driver.get(self.__URL)

    def __start_visible_session(self, profile_name=None, wait_for_login=True):
        options = self.__browser_options
        options.headless = False
        self.__refresh_profile_list()

        if profile_name is not None and profile_name not in self.__browser_profile_list:
            raise ValueError(
                'The specified profile_name was not found. Make sure the name is correct.')

        self.__start_session(options, profile_name, wait_for_login)

    def __start_invisible_session(self, profile_name=None):
        self.__refresh_profile_list()
        if profile_name is not None and profile_name not in self.__browser_profile_list:
            raise ValueError(
                'The specified profile_name was not found. Make sure the name is correct.')

        self.__start_session(self.__browser_options, profile_name)

    def set_browser(self, browser):
        if type(browser) == str:
            if browser.lower() == 'chrome':
                self.__browser_choice = CHROME
            elif browser.lower() == 'firefox':
                self.__browser_choice = FIREFOX
            else:
                raise ValueError(
                    'The specified browser is invalid. Try to use "chrome" or "firefox" instead.')
        else:
            if browser == CHROME:
                pass
            elif browser == FIREFOX:
                pass
            else:
                raise ValueError(
                    'Browser type invalid. Try to use WaWebSession.CHROME or WaWebSession.FIREFOX instead.')

            self.__browser_choice = browser

    def get_active_session(self, use_profile=None):
        profile_storage_dict = {}
        use_profile_list = []
        self.__refresh_profile_list()

        if use_profile and use_profile not in self.__browser_profile_list:
            raise ValueError('Profile does not exist: %s', use_profile)
        elif use_profile is None:
            return self.__get_profile_storage()
        elif use_profile and use_profile in self.__browser_profile_list:
            use_profile_list.append(use_profile)
        elif type(use_profile) == list:
            use_profile_list.extend(self.__browser_profile_list)
        else:
            raise ValueError(
                "Invalid profile provided. Make sure you provided a list of profiles or a profile name.")

        for profile in use_profile_list:
            profile_storage_dict[profile] = self.__get_profile_storage(profile)

        return profile_storage_dict

    def create_new_session(self):
        return self.__get_profile_storage()

    def access_by_obj(self, wa_profile_list):
        verified_wa_profile_list = False
        for object_store_obj in wa_profile_list:
            if 'WASecretBundle' in object_store_obj['key']:
                verified_wa_profile_list = True
                break

        if not verified_wa_profile_list:
            raise ValueError(
                'This is not a valid profile list. Make sure you only pass one session to this method.')

        self.__start_visible_session(wait_for_login=False)
        self.__driver.execute_script('window.waScript = {};'
                                     'window.waScript.insertDone = 0;'
                                     'window.waScript.jsonObj = undefined;'
                                     'window.waScript.setAllObjects = function (_jsonObj) {'
                                     'window.waScript.jsonObj = _jsonObj;'
                                     'window.waScript.dbName = "wawc";'
                                     'window.waScript.osName = "user";'
                                     'window.waScript.db;'
                                     'window.waScript.transaction;'
                                     'window.waScript.objectStore;'
                                     'window.waScript.clearRequest;'
                                     'window.waScript.addRequest;'
                                     'window.waScript.request = indexedDB.open(window.waScript.dbName);'
                                     'window.waScript.request.onsuccess = function(event) {'
                                     'window.waScript.db = event.target.result;'
                                     'window.waScript.transaction = window.waScript.db.transaction('
                                     'window.waScript.osName, "readwrite");'
                                     'window.waScript.objectStore = window.waScript.transaction.objectStore('
                                     'window.waScript.osName);'
                                     'window.waScript.clearRequest = window.waScript.objectStore.clear();'
                                     'window.waScript.clearRequest.onsuccess = function(clearEvent) {'
                                     'for (var i=0; i<window.waScript.jsonObj.length; i++) {'
                                     'window.waScript.addRequest = window.waScript.objectStore.add('
                                     'window.waScript.jsonObj[i]);'
                                     'window.waScript.addRequest.onsuccess = function(addEvent) {'
                                     'window.waScript.insertDone++;'
                                     '};'
                                     '}'
                                     '};'
                                     '};'
                                     '}')
        self.__driver.execute_script(
            'window.waScript.setAllObjects(arguments[0]);', wa_profile_list)

        while not self.__driver.execute_script(
                'return (window.waScript.insertDone == window.waScript.jsonObj.length);'):
            time.sleep(1)

        self.__driver.refresh()

        # while True:
        #     try:
        #         _ = self.__driver.window_handles
        #         time.sleep(1)
        #     except WebDriverException:
        #         break

    def access_by_file(self, profile_file):
        profile_file = os.path.normpath(profile_file)

        if os.path.isfile(profile_file):
            with open(profile_file, 'r') as file:
                wa_profile_list = json.load(file)

            verified_wa_profile_list = False
            for object_store_obj in wa_profile_list:
                if 'WASecretBundle' in object_store_obj['key']:
                    verified_wa_profile_list = True
                    break
            if verified_wa_profile_list:
                self.access_by_obj(wa_profile_list)
            else:
                raise ValueError('There might be multiple profiles stored in this file.'
                                 ' Make sure you only pass one WaSession file to this method.')
        else:
            raise FileNotFoundError(
                'Make sure you pass a valid WaSession file to this method.')

    def save_profile(self, wa_profile_list, file_path):
        file_path = os.path.normpath(file_path)

        verified_wa_profile_list = False
        for object_store_obj in wa_profile_list:
            if 'key' in object_store_obj:
                if 'WASecretBundle' in object_store_obj['key']:
                    verified_wa_profile_list = True
                    break
        if verified_wa_profile_list:
            with open(file_path, 'w') as file:
                json.dump(wa_profile_list, file, indent=4)
        else:
            saved_profiles = 0
            for profile_name in wa_profile_list.keys():
                profile_storage = wa_profile_list[profile_name]
                verified_wa_profile_list = False
                for object_store_obj in profile_storage:
                    if 'key' in object_store_obj:
                        if 'WASecretBundle' in object_store_obj['key']:
                            verified_wa_profile_list = True
                            break
                if verified_wa_profile_list:
                    single_profile_name = os.path.basename(
                        file_path) + '-' + profile_name
                    self.save_profile(profile_storage, os.path.join(
                        os.path.dirname(file_path), single_profile_name))
                    saved_profiles += 1
            if saved_profiles > 0:
                pass
            else:
                raise ValueError(
                    'Could not find any profiles in the list. Make sure to specified file path is correct.')
