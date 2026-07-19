"""
ui_indir.py — İndir sekmesi
Oturum, URL, video indirme + otomatik yorum scrape → montaj aktarımı
"""

import os
import sys
import time
import json
import shutil
import tempfile
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox

from config import C, FONT_MONO, COOKIE_FILE, SCREENSHOT_TOOL
from logic_insta import (
    session_exists, session_age_hours,
    save_cookies, delete_session,
    make_login_driver, load_cookies_to_driver,
    open_instagram_page, snapinsta_download, latest_file
)


class IndirTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app           = app
        self._login_driver = None

        self.url_var      = tk.StringVar()
        self.headless_var = tk.BooleanVar(value=True)
        self.folder_var   = tk.StringVar()

        self.columnconfigure(0, weight=1, minsize=400)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        self._build_left()
        self._build_right()

    # ─────────────────────────────────────────
    #  SOL PANEL
    # ─────────────────────────────────────────
    def _build_left(self):
        left = tk.Frame(self, bg=C["surface"],
                        highlightthickness=1,
                        highlightbackground=C["border"])
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=16)

        # ── Oturum ────────────────────────────
        self._sec(left, "OTURUM")
        sc = self._card(left)

        self.session_var = tk.StringVar()
        self.session_lbl = tk.Label(sc, textvariable=self.session_var,
                                     font=("Consolas", 9, "bold"),
                                     bg=C["card"])
        self.session_lbl.pack(anchor=tk.W, pady=(0, 8))
        self._refresh_session()

        br = tk.Frame(sc, bg=C["card"])
        br.pack(fill=tk.X)
        self.btn_login   = self._btn(br, "⊕ Giriş Yap", self._open_login, C["accent"])
        self.btn_login.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_confirm = self._btn(br, "✓ Tamam", self._confirm_login, C["ok"])
        self.btn_confirm.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_confirm.config(state=tk.DISABLED)
        self._btn(br, "✗ Sil", self._delete, C["err"]).pack(side=tk.LEFT)

        tk.Label(sc,
                 text="① Giriş Yap → Chrome açılır\n② Giriş bitince Tamam'a bas",
                 fg=C["sub"], bg=C["card"], font=FONT_MONO,
                 justify=tk.LEFT).pack(anchor=tk.W, pady=(8, 0))

        # ── URL ───────────────────────────────
        self._sec(left, "URL & AYARLAR")
        uc = self._card(left)
        self._lbl(uc, "Instagram Reels URL")
        self._entry(uc, self.url_var)

        hf = tk.Frame(uc, bg=C["card"])
        hf.pack(anchor=tk.W, pady=(4, 0))
        tk.Checkbutton(hf, text="Headless mod (arka planda)",
                       variable=self.headless_var,
                       fg=C["sub"], bg=C["card"],
                       selectcolor=C["border"],
                       activebackground=C["card"],
                       font=FONT_MONO).pack(side=tk.LEFT)

        # ── Eylem Butonları ───────────────────
        self._sec(left, "EYLEM")
        ac = self._card(left)

        # Ana buton: Video + Otomatik Yorum SS (tam akış)
        self.btn_auto = self._btn(
            ac,
            "🚀  VİDEO + OTOMATİK YORUM SS → MONTAJ",
            self._start_auto,
            C["accent"]
        )
        self.btn_auto.pack(fill=tk.X, pady=(0, 5))

        # Manuel SS (eski yöntem)
        self.btn_manual = self._btn(
            ac, "📷  VİDEO + MANUEL SS", self._start_manual, "#7a3a00"
        )
        self.btn_manual.pack(fill=tk.X, pady=(0, 4))

        # Sadece video
        self.btn_video = self._btn(
            ac, "⬇  SADECE VİDEO", self._start_video, "#1e4d1e"
        )
        self.btn_video.pack(fill=tk.X)

        # ── Progress ─────────────────────────
        self.progress = ttk.Progressbar(left, mode="indeterminate", length=360)
        s = ttk.Style()
        s.theme_use("default")
        s.configure("TProgressbar",
                     troughcolor=C["card"],
                     background=C["accent"],
                     thickness=3)
        self.progress.pack(padx=14, pady=8)

        # ── Log ───────────────────────────────
        self._sec(left, "LOG")
        lf = tk.Frame(left, bg=C["card"],
                      highlightthickness=1, highlightbackground=C["border"])
        lf.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        self.log_box = tk.Text(lf, bg="#07070f", fg="#00ff88",
                                font=FONT_MONO, bd=0, padx=8, pady=6,
                                state=tk.DISABLED, height=12, wrap=tk.WORD)
        sb = tk.Scrollbar(lf, command=self.log_box.yview, bg=C["card"])
        self.log_box.configure(yscrollcommand=sb.set)
        self.log_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        for tag, col in [
            ("ok",   C["ok"]),
            ("err",  C["err"]),
            ("warn", C["warn"]),
            ("info", C["info"]),
            ("dim",  C["sub"]),
        ]:
            self.log_box.tag_configure(tag, foreground=col)

        self._log("Hazır. Önce oturum aç.", "warn")

    # ─────────────────────────────────────────
    #  SAĞ PANEL
    # ─────────────────────────────────────────
    def _build_right(self):
        right = tk.Frame(self, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew",
                   padx=(8, 16), pady=16)

        tk.Label(right,
                 text="Klasörden de başlayabilirsin",
                 fg=C["sub"], bg=C["bg"],
                 font=FONT_MONO).pack(anchor=tk.W, pady=(6, 4))

        cf = tk.Frame(right, bg=C["card"],
                      highlightthickness=1, highlightbackground=C["border"])
        cf.pack(fill=tk.X, pady=(0, 10))
        inner = tk.Frame(cf, bg=C["card"])
        inner.pack(fill=tk.X, padx=12, pady=10)

        self._lbl(inner, "Klasör seç (video + SS'ler)")
        row = tk.Frame(inner, bg=C["card"])
        row.pack(fill=tk.X)
        tk.Entry(row, textvariable=self.folder_var,
                 bg=C["surface"], fg=C["text"],
                 font=FONT_MONO, bd=0,
                 insertbackground=C["text"],
                 highlightthickness=1,
                 highlightbackground=C["border"]
                 ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self._btn(row, "...", self._pick_folder, C["accent"]
                  ).pack(side=tk.LEFT, padx=(6, 0))
        self._btn(inner, "→  Montaj Sayfasına Yükle",
                  self._load_to_montaj, C["accent"]
                  ).pack(fill=tk.X, pady=(8, 0))

        # ── Bilgi kutusu ────────────────────────
        info_f = tk.Frame(right, bg=C["card"],
                           highlightthickness=1,
                           highlightbackground=C["border"])
        info_f.pack(fill=tk.X, pady=(10, 0))
        info_inner = tk.Frame(info_f, bg=C["card"])
        info_inner.pack(fill=tk.X, padx=12, pady=10)

        tk.Label(info_inner,
                 text="🚀 OTOMATİK AKIŞ",
                 fg=C["accent2"], bg=C["card"],
                 font=("Consolas", 10, "bold")).pack(anchor=tk.W)
        tk.Label(info_inner,
                 text=(
                     "① URL'yi gir\n"
                     "② 'VİDEO + OTOMATİK YORUM SS → MONTAJ' tıkla\n"
                     "③ Video indirilir + yorumlar otomatik çekilir\n"
                     "④ Metin yorumlar TTS alanına, GIF/resim\n"
                     "   yorumlar olduğu gibi Montaj sekmesine aktarılır"
                 ),
                 fg=C["sub"], bg=C["card"],
                 font=("Consolas", 8),
                 justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        # ── Son çıktı ─────────────────────────
        tk.Label(right, text="Son işlem çıktısı:",
                 fg=C["sub"], bg=C["bg"],
                 font=FONT_MONO).pack(anchor=tk.W, pady=(16, 4))
        self.last_lbl = tk.Label(right, text="—",
                                  fg=C["text"], bg=C["card"],
                                  font=FONT_MONO, anchor=tk.W, padx=10,
                                  highlightthickness=1,
                                  highlightbackground=C["border"],
                                  cursor="hand2")
        self.last_lbl.pack(fill=tk.X)
        self.last_lbl.bind("<Button-1>", self._open_last_folder)

    # ─────────────────────────────────────────
    #  UI YARDIMCILARI
    # ─────────────────────────────────────────
    def _sec(self, p, text):
        f = tk.Frame(p, bg=p["bg"])
        f.pack(fill=tk.X, padx=14, pady=(10, 2))
        # Küçük renkli çizgi + başlık
        tk.Canvas(f, width=3, height=13,
                  bg=C["accent"], highlightthickness=0
                  ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(f, text=text, fg=C["accent2"], bg=p["bg"],
                 font=("Consolas", 8, "bold")).pack(side=tk.LEFT)

    def _card(self, p):
        outer = tk.Frame(p, bg=C["card"],
                         highlightthickness=1,
                         highlightbackground=C["border"])
        outer.pack(fill=tk.X, padx=14, pady=(0, 6))
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill=tk.X, padx=10, pady=8)
        return inner

    def _lbl(self, p, text):
        tk.Label(p, text=text, fg=C["sub"], bg=p["bg"],
                 font=("Consolas", 8, "bold")).pack(anchor=tk.W, pady=(4, 1))

    def _entry(self, p, var):
        e = tk.Entry(p, textvariable=var,
                     bg=C["surface"], fg=C["text"],
                     insertbackground=C["text"],
                     font=FONT_MONO, bd=0,
                     highlightthickness=1,
                     highlightbackground=C["border"],
                     highlightcolor=C["accent"])
        e.pack(fill=tk.X, ipady=5, pady=(0, 2))
        return e

    def _btn(self, p, text, cmd, color):
        b = tk.Button(p, text=text, command=cmd,
                      bg=color, fg="white",
                      font=("Consolas", 9, "bold"),
                      bd=0, padx=10, pady=7,
                      cursor="hand2",
                      activebackground=color,
                      relief=tk.FLAT)
        lc = self._lighten(color)
        b.bind("<Enter>", lambda e: b.config(bg=lc))
        b.bind("<Leave>", lambda e: b.config(bg=color))
        return b

    def _lighten(self, h):
        h = h.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"#{min(r+30,255):02x}{min(g+30,255):02x}{min(b+30,255):02x}"

    def _log(self, msg, tag=""):
        self.log_box.config(state=tk.NORMAL)
        self.log_box.insert(tk.END, f"[{time.strftime('%H:%M:%S')}] {msg}\n", tag)
        self.log_box.see(tk.END)
        self.log_box.config(state=tk.DISABLED)

    def _busy(self, yes):
        state = tk.DISABLED if yes else tk.NORMAL
        for b in [self.btn_auto, self.btn_manual, self.btn_video]:
            b.config(state=state)
        if yes:
            self.progress.start(12)
        else:
            self.progress.stop()

    # ─────────────────────────────────────────
    #  OTURUM
    # ─────────────────────────────────────────
    def _refresh_session(self):
        if session_exists():
            age = session_age_hours()
            self.session_var.set(f"● Aktif oturum ({age:.1f}sa önce)")
            self.session_lbl.config(fg=C["ok"])
        else:
            self.session_var.set("○ Oturum yok")
            self.session_lbl.config(fg=C["err"])
        self.app.refresh_session_nav()

    def _open_login(self):
        if self._login_driver:
            self._log("Giriş tarayıcısı zaten açık!", "warn")
            return
        threading.Thread(target=self._login_thread, daemon=True).start()

    def _login_thread(self):
        self._log("Chrome açılıyor...", "info")
        self.btn_login.config(state=tk.DISABLED)
        self._login_driver = make_login_driver()
        self._log("Giriş yap, sonra 'Tamam' butonuna bas.", "warn")
        self.after(0, lambda: self.btn_confirm.config(state=tk.NORMAL))

    def _confirm_login(self):
        if not self._login_driver:
            return
        try:
            url = self._login_driver.current_url
            if "login" in url or "challenge" in url:
                messagebox.showwarning("Uyarı", "Henüz giriş tamamlanmadı!")
                return
            n = save_cookies(self._login_driver)
            self._log(f"{n} cookie kaydedildi ✓", "ok")
            self._login_driver.quit()
            self._login_driver = None
            self.btn_login.config(state=tk.NORMAL)
            self.btn_confirm.config(state=tk.DISABLED)
            self._refresh_session()
            messagebox.showinfo("Başarılı!", "Oturum kaydedildi!")
        except Exception as e:
            self._log(f"Cookie hatası: {e}", "err")

    def _delete(self):
        delete_session()
        if self._login_driver:
            try:
                self._login_driver.quit()
            except Exception:
                pass
            self._login_driver = None
        self.btn_login.config(state=tk.NORMAL)
        self.btn_confirm.config(state=tk.DISABLED)
        self._refresh_session()
        self._log("Oturum silindi.", "warn")

    # ─────────────────────────────────────────
    #  EYLEMLER
    # ─────────────────────────────────────────
    def _dl_path(self):
        return os.path.join(
            os.environ.get("USERPROFILE", os.path.expanduser("~")),
            "Downloads"
        )

    def _start_video(self):
        url = self.url_var.get().strip()
        if not url or "instagram.com" not in url:
            messagebox.showerror("Hata", "Geçerli URL gir")
            return
        threading.Thread(target=self._t_video, args=(url,), daemon=True).start()

    def _t_video(self, url):
        self._busy(True)
        dl      = self._dl_path()
        out_dir = os.path.join(dl, f"insta_{time.strftime('%Y%m%d_%H%M%S')}")
        os.makedirs(out_dir, exist_ok=True)
        cur = snapinsta_download(url, dl, self._log)
        if cur:
            dest = os.path.join(out_dir, os.path.basename(cur))
            shutil.move(cur, dest)
            self._log(f"Kaydedildi → {dest}", "ok")
            self.after(0, lambda: self.last_lbl.config(text=out_dir))
        self._busy(False)

    def _start_manual(self):
        url = self.url_var.get().strip()
        if not url or "instagram.com" not in url:
            messagebox.showerror("Hata", "Geçerli URL gir")
            return
        if not session_exists():
            messagebox.showerror("Hata", "Önce giriş yap!")
            return
        threading.Thread(target=self._t_manual, args=(url,), daemon=True).start()

    def _t_manual(self, url):
        self._busy(True)
        dl      = self._dl_path()
        out_dir = os.path.join(dl, f"insta_{time.strftime('%Y%m%d_%H%M%S')}")
        os.makedirs(out_dir, exist_ok=True)
        signal  = os.path.join(tempfile.gettempdir(), "insta_ss_signal.json")
        if os.path.exists(signal):
            os.remove(signal)

        vresult = [None]
        def vt():
            cur = snapinsta_download(url, dl, self._log)
            if cur:
                dest = os.path.join(out_dir, os.path.basename(cur))
                shutil.move(cur, dest)
                vresult[0] = dest
        vthread = threading.Thread(target=vt, daemon=True)
        vthread.start()

        driver = open_instagram_page(url, self._log)
        if not driver:
            self._busy(False)
            return

        tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), SCREENSHOT_TOOL)
        if not os.path.exists(tool):
            self._log(f"{SCREENSHOT_TOOL} bulunamadı!", "err")
            driver.quit()
            self._busy(False)
            return

        self._log("SS aracı açılıyor...", "warn")
        subprocess.Popen([sys.executable, tool,
                          "--output", out_dir,
                          "--signal", signal,
                          "--start",  "1"])

        for _ in range(600):
            if os.path.exists(signal):
                break
            time.sleep(1)

        ss_files = []
        try:
            sig      = json.load(open(signal))
            ss_files = sig.get("files", [])
            self._log(f"{len(ss_files)} SS kaydedildi", "ok")
        except Exception:
            pass

        try:
            driver.quit()
        except Exception:
            pass

        self._log("Video bekleniyor...", "info")
        vthread.join(timeout=120)
        self._log(f"Tamamlandı! Klasör: {out_dir}", "ok")

        self.after(0, lambda: self.last_lbl.config(text=out_dir))
        self.after(0, lambda: self.app.load_to_montaj(out_dir))
        messagebox.showinfo("Bitti!", f"Video + {len(ss_files)} SS hazır!\n\n{out_dir}")
        self._busy(False)

    # ─────────────────────────────────────────
    #  OTOMATİK YORUM SS + MONTAJ AKTARIMI
    # ─────────────────────────────────────────
    def _start_auto(self):
        url = self.url_var.get().strip()
        if not url or "instagram.com" not in url:
            messagebox.showerror("Hata", "Geçerli Instagram URL gir")
            return
        cookie_path = self.app.get_cookie_path()
        if not os.path.exists(cookie_path):
            messagebox.showerror(
                "Oturum Yok",
                f"Cookie dosyası bulunamadı: {cookie_path}\n\n"
                "Önce 'Giriş Yap' ile oturum aç."
            )
            return
        threading.Thread(
            target=self._t_auto,
            args=(url, cookie_path),
            daemon=True
        ).start()

    def _t_auto(self, url, cookie_path):
        self._busy(True)
        dl      = self._dl_path()
        out_dir = os.path.join(dl, f"insta_{time.strftime('%Y%m%d_%H%M%S')}")
        os.makedirs(out_dir, exist_ok=True)

        self._log("─── OTOMATİK AKIŞ BAŞLADI ───", "info")

        # ── 1. Video önce indir (süreyi bilmek lazım) ─────────────────────
        self._log("① Video indiriliyor...", "info")
        video_path    = None
        video_seconds = 30.0  # fallback

        cur = snapinsta_download(url, dl, self._log)
        if cur:
            dest = os.path.join(out_dir, os.path.basename(cur))
            shutil.move(cur, dest)
            video_path = dest
            self._log(f"✓ Video: {os.path.basename(dest)}", "ok")
            # Gerçek süreyi al
            try:
                from _moviepy_compat import VideoFileClip
                clip = VideoFileClip(dest)
                video_seconds = clip.duration
                clip.close()
                self._log(f"  Video süresi: {video_seconds:.1f}sn", "dim")
            except Exception:
                pass
        else:
            self._log("Video indirilemedi, yorum scrape devam ediyor...", "warn")

        # ── 2. Yorum SS (gerçek süreyle) ──────────────────────────────────
        self._log(f"② Yorumlar çekiliyor (süre: {video_seconds:.1f}sn)...", "info")
        ss_data = []
        try:
            from logic_auto_comments import auto_screenshot_comments
            ss_dir  = os.path.join(out_dir, "comments")
            ss_data = auto_screenshot_comments(
                url=url,
                output_dir=ss_dir,
                cookie_path=cookie_path,
                video_seconds=video_seconds,
                log_fn=self._log
            )
        except ImportError:
            self._log("logic_auto_comments.py bulunamadı!", "err")
        except Exception as e:
            self._log(f"Yorum çekme hatası: {e}", "err")

        if ss_data:
            self._log(f"✓ {len(ss_data)} yorum SS çekildi", "ok")
        else:
            self._log("Yorum SS çekilemedi, devam ediliyor...", "warn")

        self._log(f"Klasör: {out_dir}", "ok")
        self.after(0, lambda: self.last_lbl.config(text=out_dir))

        # ── 4. Montaja aktar ─────────────────
        if ss_data:
            self._log("④ Montaj sekmesine aktarılıyor...", "info")
            self.after(0, lambda: self.app.load_to_montaj_with_ss(out_dir, ss_data))
            metin_count = sum(1 for _, m in ss_data if m)
            media_count = sum(1 for _, m in ss_data if not m)
            messagebox.showinfo(
                "Otomatik Akış Tamamlandı!",
                f"✓ {len(ss_data)} yorum aktarıldı\n"
                f"  • {metin_count} metin yorum → TTS alanı dolduruldu\n"
                f"  • {media_count} GIF/resim yorum\n\n"
                f"Montaj sekmesi açıldı. Freeze sürelerini ayarla ve EDİTLE!"
            )
        else:
            self.after(0, lambda: self.app.load_to_montaj(out_dir))
            messagebox.showinfo(
                "Tamamlandı",
                "Video indirildi.\n"
                "Yorum SS çekilemedi, SS'leri manuel ekleyebilirsin."
            )

        self._busy(False)

    # ─────────────────────────────────────────
    #  KLASÖR
    # ─────────────────────────────────────────
    def _pick_folder(self):
        from tkinter import filedialog
        path = filedialog.askdirectory()
        if path:
            self.folder_var.set(path)

    def _load_to_montaj(self):
        folder = self.folder_var.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror("Hata", "Geçerli klasör seç")
            return
        self.app.load_to_montaj(folder)

    def _open_last_folder(self, event=None):
        path = self.last_lbl.cget("text")
        if os.path.isdir(path):
            try:
                os.startfile(path)
            except Exception:
                pass