"""
logic_auto_comments.py
- Yorum butonu: svg[aria-label] → parent div[role=button] → tikla
- Yorumlar: starts-with(mount_0_0_) + div[n] dongusu ile tara
- Like sayisina gore sirala, en iyi N tanesinin SS al
"""

import os
import re
import time
import pickle
import unicodedata
import urllib.request

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_OK = True
except ImportError:
    SELENIUM_OK = False


SECS_PER_COMMENT = 7
MIN_COMMENTS     = 3
MAX_COMMENTS     = 10
CANDIDATE_MULT   = 3

# Yorum container base path - mount ID starts-with ile bypass
_BASE = (
    "//*[starts-with(@id,'mount_0_0_')]"
    "/div/div/div[2]/div/div/div[2]/div/div/div[1]"
    "/div[1]/div/div/div/div[1]/div/div[2]/div[2]"
)


def calc_comment_count(video_seconds: float) -> int:
    n = round(video_seconds / SECS_PER_COMMENT)
    return max(MIN_COMMENTS, min(MAX_COMMENTS, n))


def _clean_text(text: str) -> str:
    if not text:
        return ""
    result = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith(("L", "N", "Z")):
            result.append(ch)
        else:
            result.append(" ")
    return " ".join("".join(result).split())


def _parse_likes(text: str) -> int:
    if not text:
        return 0
    text = text.strip()
    text = re.sub(r'\s*(likes|beğenme|beğeni|begeni|like)\s*', '', text, flags=re.IGNORECASE)
    text = text.replace(',', '').replace('.', '').strip()
    m = re.match(r'^(\d+)\s*([KkMm]?)$', text)
    if not m:
        return 0
    n = int(m.group(1))
    s = m.group(2).upper()
    if s == 'K': n *= 1000
    elif s == 'M': n *= 1_000_000
    return n


def _gif_to_mp4(gif_src: str, out_path: str, log) -> bool:
    try:
        tmp = out_path.replace(".mp4", "_tmp.gif")
        log("  GIF indiriliyor...", "dim")
        req = urllib.request.Request(gif_src, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            with open(tmp, "wb") as f:
                f.write(r.read())
        from _moviepy_compat import VideoFileClip
        from moviepy import vfx
        # audio=False ile ac - AudioReader hic baslamasin
        clip = VideoFileClip(tmp, audio=False)
        MIN_DUR = 3.0
        if clip.duration < MIN_DUR:
            loops = int(MIN_DUR / clip.duration) + 1
            clip = clip.with_effects([vfx.Loop(n=loops)]).subclipped(0, MIN_DUR)
        clip.write_videofile(out_path, codec="libx264", audio=False, logger=None)
        clip.close()
        try:
            os.remove(tmp)
        except Exception:
            pass
        log("  GIF → MP4 OK", "ok")
        return True
    except Exception as e:
        log(f"  GIF hatasi: {e}", "warn")
        return False


def _make_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-extensions")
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


def _load_cookies(driver, cookie_path, log):
    if not os.path.exists(cookie_path):
        log("Cookie dosyasi yok!", "err")
        return False
    driver.get("https://www.instagram.com/")
    time.sleep(2)
    try:
        with open(cookie_path, "rb") as f:
            cookies = pickle.load(f)
    except Exception as e:
        log(f"Cookie okunamadi: {e}", "err")
        return False
    for c in cookies:
        c.pop("expiry", None)
        try:
            driver.add_cookie(c)
        except Exception:
            pass
    driver.refresh()
    time.sleep(3)
    if "login" in driver.current_url:
        log("Cookie gecersiz!", "err")
        return False
    log("Cookie ile giris OK", "ok")
    return True


def _goto_url(driver, url, log):
    try:
        driver.get(url)
        time.sleep(4)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH, "//article | //main")))
        log("Sayfa yuklendi OK", "ok")
        return True
    except Exception as e:
        log(f"Sayfa yuklenemedi: {e}", "err")
        return False


def _close_popups(driver):
    for xp in [
        "//button[contains(text(),'Not Now')]",
        "//button[contains(text(),'Simdi Degil')]",
        "//button[@aria-label='Close']",
    ]:
        try:
            WebDriverWait(driver, 2).until(
                EC.element_to_be_clickable((By.XPATH, xp))).click()
            time.sleep(0.5)
        except Exception:
            pass


def _open_comment_panel(driver, log):
    """
    svg[aria-label=Yorum/Comment] bul → parent div[role=button] → tikla
    """
    COMMENT_BTN_XPATH = (
        "//div[@role='button']"
        "//*[local-name()='svg' and "
        "(@aria-label='Yorum' or @aria-label='Comment' or @aria-label='Yorum yap')]"
    )
    try:
        svg_el = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH, COMMENT_BTN_XPATH))
        )
        btn = driver.execute_script(
            "var el = arguments[0];"
            "while(el && el.getAttribute('role') !== 'button') el = el.parentElement;"
            "return el;",
            svg_el
        )
        if not btn:
            log("role=button parent bulunamadi!", "err")
            return False
        driver.execute_script("arguments[0].click();", btn)
        log("Yorum butonuna tiklandi, 5sn bekleniyor...", "info")
        time.sleep(5)
        log("Yorum paneli acildi OK", "ok")
        return True
    except Exception as e:
        log(f"Yorum butonu bulunamadi: {e}", "err")
        return False


def _get_like_count(driver, n: int) -> int:
    """div[n] icindeki begeni sayisini oku."""
    xp = f"{_BASE}/div[{n}]//div[2]/div[1]/div[2]/div[1]/span/span"
    try:
        els = driver.find_elements(By.XPATH, xp)
        for el in els:
            txt = el.text.strip()
            if txt:
                val = _parse_likes(txt)
                if val >= 0:
                    return val
    except Exception:
        pass
    return 0


def _screenshot_row(driver, n: int, out_path: str, log) -> bool:
    """div[n] icindeki yorum satirinin SS'ini al."""
    xp = f"{_BASE}/div[{n}]"
    for attempt in range(2):
        try:
            row = driver.find_element(By.XPATH, xp)
            # children[0] = asil yorum
            content_el = driver.execute_script(
                "var r = arguments[0];"
                "return r.children.length >= 1 ? r.children[0] : r;",
                row)

            # "Cevirisine bak" / "See translation" butonunu gizle
            driver.execute_script("""
                var el = arguments[0];
                var all = el.querySelectorAll('span, div, a');
                for (var i = 0; i < all.length; i++) {
                    var t = all[i].textContent.trim();
                    if (t === 'Çevirisine bak' || t === 'See translation') {
                        all[i].style.display = 'none';
                    }
                }
            """, content_el)

            driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", content_el)
            time.sleep(0.4)
            content_el.screenshot(out_path)
            return True
        except Exception as e:
            if attempt == 0:
                time.sleep(1)
                continue
            log(f"  SS hatasi div[{n}]: {e}", "warn")
    return False


def _get_gif_src(driver, n: int) -> str:
    """div[n] icinde GIF/resim varsa src'yi don, yoksa bos string."""
    xp = f"{_BASE}/div[{n}]//img"
    try:
        imgs = driver.find_elements(By.XPATH, xp)
        for img in imgs:
            src = img.get_attribute("src") or ""
            if not src or "150x150" in src or "s150x150" in src:
                continue
            if len(src) > 30:
                sl = src.lower()
                if ("giphy.com" in sl or "tenor.com" in sl or
                        "media.giphy" in sl or
                        re.search(r"\.gif($|\?)", sl)):
                    return src
    except Exception:
        pass
    return ""


def _get_gif_duration(driver, n: int) -> float:
    """GIF elementinin sure bilgisini al. Bulamazsa 3.0sn don."""
    xp = f"{_BASE}/div[{n}]//img"
    try:
        imgs = driver.find_elements(By.XPATH, xp)
        for img in imgs:
            src = img.get_attribute("src") or ""
            if not src or "150x150" in src:
                continue
            sl = src.lower()
            if ("giphy.com" in sl or "tenor.com" in sl or
                    re.search(r"\.gif($|\?)", sl)):
                # JS ile naturalWidth kontrolu - yuklenip yuklenmedigini anla
                w = driver.execute_script(
                    "return arguments[0].naturalWidth;", img)
                if w and w > 10:
                    return 3.0  # GIF sure bilgisi DOM'da yok, sabit 3sn
    except Exception:
        pass
    return 3.0


def _record_element(driver, n: int, out_path: str, duration: float, log) -> bool:
    """
    GIF yorumu icin element ekran kaydi:
    Belirtilen sure boyunca element screenshot'larini al,
    PIL ile MP4'e donustur.
    """
    try:
        from PIL import Image
        import io, struct
    except ImportError:
        log("  Pillow yuklu degil, screenshot'a dusuyorum", "warn")
        return False

    xp = f"{_BASE}/div[{n}]"
    try:
        row = driver.find_element(By.XPATH, xp)
        content_el = driver.execute_script(
            "var r = arguments[0];"
            "return r.children.length >= 1 ? r.children[0] : r;",
            row)
        driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", content_el)
        time.sleep(0.3)
    except Exception as e:
        log(f"  Element bulunamadi: {e}", "warn")
        return False

    # Frame'leri topla
    fps      = 10   # saniyede 10 kare yeterli
    interval = 1.0 / fps
    total    = max(int(duration * fps), 5)
    frames   = []

    log(f"  Ekran kaydi basliyor ({duration:.1f}sn, {total} kare)...", "dim")
    for i in range(total):
        t0 = time.time()
        try:
            png = content_el.screenshot_as_png
            img = Image.open(io.BytesIO(png)).convert("RGB")
            frames.append(img)
        except Exception:
            if frames:
                frames.append(frames[-1])  # son kareyi tekrarla
        elapsed = time.time() - t0
        wait    = interval - elapsed
        if wait > 0:
            time.sleep(wait)

    if not frames:
        log("  Hic kare alinamadi", "warn")
        return False

    # PIL frame'lerini MP4'e cevir (imageio veya opencv)
    try:
        import imageio
        writer = imageio.get_writer(out_path, fps=fps, codec="libx264",
                                    quality=7, macro_block_size=None)
        import numpy as np
        for f in frames:
            writer.append_data(np.array(f))
        writer.close()
        log(f"  Ekran kaydi OK ({len(frames)} kare)", "ok")
        return True
    except Exception:
        pass

    # imageio yoksa opencv dene
    try:
        import cv2
        import numpy as np
        h, w = np.array(frames[0]).shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        vw = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
        for f in frames:
            arr = np.array(f)
            vw.write(cv2.cvtColor(arr, cv2.COLOR_RGB2BGR))
        vw.release()
        log(f"  Ekran kaydi OK (opencv, {len(frames)} kare)", "ok")
        return True
    except Exception as e:
        log(f"  MP4 yazma hatasi: {e}", "warn")
        return False


def _get_comment_text(driver, n: int) -> str:
    """div[n] icindeki yorum metnini oku."""
    xp = f"{_BASE}/div[{n}]//div[1]/div/div[2]/div[1]/div[1]/div/div[2]/span"
    try:
        els = driver.find_elements(By.XPATH, xp)
        for el in els:
            txt = el.text.strip()
            if txt and len(txt) > 0:
                return txt
    except Exception:
        pass
    return ""


def auto_screenshot_comments(
    url: str,
    output_dir: str,
    cookie_path: str,
    video_seconds: float = 30.0,
    log_fn=None,
) -> list:
    """
    Donus: [(dosya_yolu, metin_veya_None), ...]
    """
    def log(msg, tag=""):
        if log_fn:
            log_fn(msg, tag)
        else:
            print(f"[{tag or '---'}] {msg}")

    if not SELENIUM_OK:
        log("Selenium kurulu degil!", "err")
        return []

    os.makedirs(output_dir, exist_ok=True)
    target_n    = calc_comment_count(video_seconds)
    candidate_n = target_n * CANDIDATE_MULT
    log(f"Video {video_seconds:.0f}sn -> hedef {target_n} yorum, {candidate_n} aday", "info")

    driver = _make_driver()
    result = []

    try:
        log("Cookie yukleniyor...", "info")
        if not _load_cookies(driver, cookie_path, log):
            driver.save_screenshot(os.path.join(output_dir, "_debug_login.png"))
            return []

        log(f"Sayfaya gidiliyor: {url}", "info")
        if not _goto_url(driver, url, log):
            driver.save_screenshot(os.path.join(output_dir, "_debug_url.png"))
            return []

        _close_popups(driver)

        if not _open_comment_panel(driver, log):
            driver.save_screenshot(os.path.join(output_dir, "_debug_btn.png"))
            return []

        # Container hazir olana kadar bekle
        log("Yorum container bekleniyor...", "info")
        container_ok = False
        for _ in range(15):
            try:
                driver.find_element(By.XPATH, _BASE)
                container_ok = True
                break
            except Exception:
                time.sleep(1)

        if not container_ok:
            log("Yorum container bulunamadi!", "err")
            driver.save_screenshot(os.path.join(output_dir, "_debug_container.png"))
            return []

        log("Yorum container hazir OK", "ok")
        time.sleep(2)

        # div[1]'den div[candidate_n]'e kadar tara
        log(f"div[1]..div[{candidate_n}] taraniyor...", "info")
        candidates = []
        for n in range(1, candidate_n + 1):
            try:
                # Satirın var olup olmadigini kontrol et
                rows = driver.find_elements(By.XPATH, f"{_BASE}/div[{n}]")
                if not rows:
                    log(f"  div[{n}] yok, duruyorum", "dim")
                    break
                likes   = _get_like_count(driver, n)
                text    = _get_comment_text(driver, n)
                gif_src = _get_gif_src(driver, n)
                tip     = "gif" if gif_src else "text"
                if tip != "text":
                    log(f"  div[{n}] GIF/Resim — atlandi", "dim")
                    continue
                candidates.append({"n": n, "likes": likes, "text": text, "tip": tip, "gif_src": gif_src})
                log(f"  div[{n}] -> {likes} like | '{text[:40]}'", "dim")
            except Exception as e:
                log(f"  div[{n}] hata: {e}", "warn")
                continue

        log(f"{len(candidates)} aday bulundu", "info")

        if not candidates:
            log("Hic yorum bulunamadi!", "err")
            driver.save_screenshot(os.path.join(output_dir, "_debug_empty.png"))
            return []

        # Like'a gore sirala, en iyi target_n tane sec
        candidates.sort(key=lambda x: x["likes"], reverse=True)
        selected = candidates[:target_n]
        log(f"Secilen {len(selected)}: "
            f"{selected[0]['likes']}...{selected[-1]['likes']} like", "info")

        # Ekran sirasina geri don (kucukten buyuge n)
        selected.sort(key=lambda x: x["n"])

        # Screenshot - sadece text yorumlar
        log("Screenshot aliniyor...", "info")
        for rank, c in enumerate(selected, 1):
            out = os.path.join(output_dir, f"yorum_ss_{rank:02d}.png")
            if _screenshot_row(driver, c["n"], out, log):
                clean = _clean_text(c["text"])
                result.append((out, clean if clean else None))
                log(f"  OK yorum_ss_{rank:02d}.png ({c['likes']} like: '{(clean or '')[:40]}')", "ok")
            else:
                log(f"  yorum_ss_{rank:02d}.png alinamadi", "warn")

    except Exception as e:
        log(f"Beklenmeyen hata: {e}", "err")
        try:
            driver.save_screenshot(os.path.join(output_dir, "_debug_crash.png"))
        except Exception:
            pass
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    log(f"Tamamlandi — {len(result)} dosya", "ok")
    return result