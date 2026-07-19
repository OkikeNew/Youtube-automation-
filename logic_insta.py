"""
logic_insta.py
"""

import os
import re
import time
import pickle
import shutil
import tempfile
import http.cookiejar

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_OK = True
except ImportError:
    SELENIUM_OK = False

try:
    import instaloader
    INSTALOADER_OK = True
except ImportError:
    INSTALOADER_OK = False

from account_manager import ig_session_path as _ig_path

def _cookie_file(): return _ig_path()

def session_exists():
    return os.path.exists(_cookie_file())

def session_age_hours():
    if not session_exists():
        return None
    return (time.time() - os.path.getmtime(_cookie_file())) / 3600

def save_cookies(driver):
    cookies = driver.get_cookies()
    with open(_cookie_file(), "wb") as f:
        pickle.dump(cookies, f)
    return len(cookies)

def delete_session():
    if os.path.exists(_cookie_file()):
        os.remove(_cookie_file())

def make_driver(headless=True):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--log-level=3")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=options)
    driver.execute_script(
        "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
    return driver

def make_login_driver():
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--window-size=1100,800")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=options)
    driver.execute_script(
        "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
    driver.get("https://www.instagram.com/accounts/login/")
    return driver

def load_cookies_to_driver(driver, log_fn=None):
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)
    if not session_exists():
        log("Cookie dosyasi yok!", "err")
        return False
    driver.get("https://www.instagram.com/")
    time.sleep(2)
    with open(_cookie_file(), "rb") as f:
        cookies = pickle.load(f)
    for c in cookies:
        c.pop("expiry", None)
        try:
            driver.add_cookie(c)
        except:
            pass
    driver.refresh()
    time.sleep(3)
    if "login" in driver.current_url:
        log("Cookie gecersiz! Yeniden giris yap.", "err")
        return False
    log("Cookie ile giris OK", "ok")
    return True

def open_instagram_page(url, log_fn=None):
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)
    driver = make_driver(headless=False)
    if not load_cookies_to_driver(driver, log_fn):
        driver.quit()
        return None
    driver.get(url)
    time.sleep(3)
    for xp in [
        "//button[contains(text(),'Not Now')]",
        "//button[contains(text(),'Simdi Degil')]",
        "//button[@aria-label='Close']",
    ]:
        try:
            WebDriverWait(driver, 3).until(
                EC.element_to_be_clickable((By.XPATH, xp))).click()
            time.sleep(1)
        except:
            pass
    log("Instagram acildi OK", "ok")
    return driver

def latest_file(path):
    try:
        files = [os.path.join(path, f) for f in os.listdir(path)
                 if os.path.isfile(os.path.join(path, f))]
        return max(files, key=os.path.getctime) if files else None
    except:
        return None

def _shortcode_from_url(url):
    m = re.search(r'/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)', url)
    return m.group(1) if m else None

def _load_cookies_to_instaloader(L, log_fn=None):
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)
    if not session_exists():
        log("Cookie yok, anonim devam...", "warn")
        return False
    try:
        with open(_cookie_file(), "rb") as f:
            sel_cookies = pickle.load(f)

        # Selenium cookie dict listesini requests.Session'a yukle
        session = L.context._session
        for c in sel_cookies:
            session.cookies.set(
                c["name"],
                c["value"],
                domain=c.get("domain", ".instagram.com"),
                path=c.get("path", "/"),
            )

        # sessionid ve csrftoken kritik — var mi kontrol et
        sessionid = session.cookies.get("sessionid", domain=".instagram.com")
        csrftoken  = session.cookies.get("csrftoken",  domain=".instagram.com")

        if not sessionid:
            log("sessionid cookie bulunamadi!", "warn")
            return False

        # Instaloader'in is_logged_in flagini elle set et
        L.context._session.headers.update({
            "X-CSRFToken": csrftoken or "",
            "X-IG-App-ID": "936619743392459",
        })

        # username'i cookie'den al (ds_user_id ile eslesir, ama string olarak kayitli)
        ig_user = session.cookies.get("ig_did", domain=".instagram.com") or "user"
        L.context.username = ig_user

        log(f"Cookie aktarildi OK (sessionid: {sessionid[:8]}...)", "ok")
        return True
    except Exception as e:
        log(f"Cookie aktarma hatasi: {e}", "warn")
        return False

def snapinsta_download(url, dl_path, log_fn=None):
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)
    if not INSTALOADER_OK:
        log("instaloader kurulu degil! pip install instaloader", "err")
        return None
    shortcode = _shortcode_from_url(url)
    if not shortcode:
        log(f"Shortcode alinamadi: {url}", "err")
        return None
    log(f"Instaloader baslatiliyor... ({shortcode})", "info")
    tmp_dir = tempfile.mkdtemp(prefix="instaloader_")
    try:
        L = instaloader.Instaloader(
            dirname_pattern=tmp_dir,
            filename_pattern="{shortcode}",
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            post_metadata_txt_pattern="",
            quiet=True,
        )
        _load_cookies_to_instaloader(L, log_fn)
        log("Video indiriliyor...", "info")
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        if not post.is_video:
            log("Bu post video degil!", "err")
            return None
        L.download_post(post, target=tmp_dir)
        mp4_files = [f for f in os.listdir(tmp_dir) if f.endswith(".mp4")]
        if not mp4_files:
            log("mp4 bulunamadi!", "err")
            return None
        src  = os.path.join(tmp_dir, mp4_files[0])
        dest = os.path.join(dl_path, mp4_files[0])
        shutil.move(src, dest)
        log(f"Video indirildi OK  {mp4_files[0]}", "ok")
        return dest
    except Exception as e:
        log(f"Video hatasi: {e}", "err")
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)