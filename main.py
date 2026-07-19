"""
main.py — Okike Content Studio
Giriş noktası. Navbar (TR/EN dil seçici, çift saat), sekme yönetimi.
"""

import tkinter as tk
import datetime
from tkinter import messagebox
from config import C, FONT_MONO, COOKIE_TR, COOKIE_EN, COOKIE_FILE
from logic_insta import session_exists, session_age_hours
from ui_indir   import IndirTab
from ui_montaj  import MontajTab
from ui_yukle   import YukleTab
from ui_ayarlar import AyarlarTab


# ── Zaman yardımcısı ──────────────────────────
try:
    from zoneinfo import ZoneInfo as _ZI
    def _dual_time():
        now = datetime.datetime.now(datetime.timezone.utc)
        tr  = now.astimezone(_ZI("Europe/Istanbul")).strftime("%H:%M")
        us  = now.astimezone(_ZI("America/New_York")).strftime("%H:%M")
        return tr, us
except Exception:
    def _dual_time():
        utc = datetime.datetime.utcnow()
        tr  = (utc + datetime.timedelta(hours=3)).strftime("%H:%M")
        us  = (utc + datetime.timedelta(hours=-4)).strftime("%H:%M")  # EDT
        return tr, us


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Okike Content Studio")
        self.root.geometry("1260x860")
        self.root.minsize(960, 640)
        self.root.configure(bg=C["bg"])

        # TR/EN dil durumu  (hangi IG hesabı/cookie kullanılacak)
        self.lang_var = tk.StringVar(value="TR")

        self._build()
        self._tick_clock()
        self.root.mainloop()

    # ─────────────────────────────────────────
    #  ANA YAPI
    # ─────────────────────────────────────────
    def _build(self):
        self._build_navbar()
        content = tk.Frame(self.root, bg=C["bg"])
        content.pack(fill=tk.BOTH, expand=True)

        self.indir_tab   = IndirTab(content, self)
        self.montaj_tab  = MontajTab(content, self)
        self.yukle_tab   = YukleTab(content, self)
        self.ayarlar_tab = AyarlarTab(content, self)

        self.tabs = {
            "indir":   self.indir_tab,
            "montaj":  self.montaj_tab,
            "yukle":   self.yukle_tab,
            "ayarlar": self.ayarlar_tab,
        }
        self.show_tab("indir")

    # ─────────────────────────────────────────
    #  NAVBAR
    # ─────────────────────────────────────────
    def _build_navbar(self):
        nav = tk.Frame(self.root, bg=C["nav"], height=52)
        nav.pack(fill=tk.X)
        nav.pack_propagate(False)

        # ── Logo ──────────────────────────────
        logo_f = tk.Frame(nav, bg=C["nav"])
        logo_f.pack(side=tk.LEFT, padx=(14, 0))
        tk.Label(logo_f, text="⬡", fg=C["accent"], bg=C["nav"],
                 font=("Consolas", 16, "bold")).pack(side=tk.LEFT)
        tk.Label(logo_f, text=" OKİKE", fg=C["text"], bg=C["nav"],
                 font=("Consolas", 13, "bold")).pack(side=tk.LEFT)
        tk.Label(logo_f, text=" STUDIO", fg=C["accent2"], bg=C["nav"],
                 font=("Consolas", 13, "bold")).pack(side=tk.LEFT)

        # ── Sekme butonları ───────────────────
        self.nav_btns = {}
        btn_f = tk.Frame(nav, bg=C["nav"])
        btn_f.pack(side=tk.LEFT, padx=18)
        for key, label in [
            ("indir",   "⬇ İNDİR"),
            ("montaj",  "✂ MONTAJ"),
            ("yukle",   "▲ YÜKLE"),
            ("ayarlar", "⚙ AYARLAR"),
        ]:
            b = tk.Button(
                btn_f, text=label,
                bg=C["nav"], fg=C["sub"],
                font=("Consolas", 10, "bold"),
                bd=0, padx=14, pady=15,
                activebackground=C["surface"],
                cursor="hand2", relief=tk.FLAT,
                command=lambda k=key: self.show_tab(k)
            )
            b.pack(side=tk.LEFT)
            self.nav_btns[key] = b

        # ── Sağ taraf: TR/EN + Saat + Oturum ─
        right_f = tk.Frame(nav, bg=C["nav"])
        right_f.pack(side=tk.RIGHT, padx=14)

        # Oturum etiketi
        self.session_lbl = tk.Label(right_f, text="",
                                     fg=C["ok"], bg=C["nav"],
                                     font=("Consolas", 8, "bold"))
        self.session_lbl.pack(side=tk.RIGHT, padx=(10, 0))

        # Ayırıcı
        tk.Label(right_f, text="│", fg=C["border"], bg=C["nav"],
                 font=("Consolas", 14)).pack(side=tk.RIGHT, padx=4)

        # ── Çift saat ──────────────────────────
        clock_f = tk.Frame(right_f, bg=C["nav"])
        clock_f.pack(side=tk.RIGHT, padx=4)

        # Amerika
        us_row = tk.Frame(clock_f, bg=C["nav"])
        self.us_row = us_row
        tk.Label(us_row, text="🇺🇸", bg=C["nav"],
                 font=("Segoe UI Emoji", 9)).pack(side=tk.LEFT)
        self.us_clock = tk.Label(us_row, text="--:--",
                                  fg=C["accent2"], bg=C["nav"],
                                  font=("Consolas", 9, "bold"))
        self.us_clock.pack(side=tk.LEFT, padx=(3, 0))

        # Türkiye - baslangicta TR aktif, US gizli
        tr_row = tk.Frame(clock_f, bg=C["nav"])
        self.tr_row = tr_row
        tr_row.pack(anchor=tk.E)
        tk.Label(tr_row, text="🇹🇷", bg=C["nav"],
                 font=("Segoe UI Emoji", 9)).pack(side=tk.LEFT)
        self.tr_clock = tk.Label(tr_row, text="--:--",
                                  fg=C["accent"], bg=C["nav"],
                                  font=("Consolas", 9, "bold"))
        self.tr_clock.pack(side=tk.LEFT, padx=(3, 0))

        # Ayırıcı
        tk.Label(right_f, text="│", fg=C["border"], bg=C["nav"],
                 font=("Consolas", 14)).pack(side=tk.RIGHT, padx=4)

        # ── TR / EN dil geçişi ─────────────────
        lang_f = tk.Frame(right_f, bg=C["nav"],
                           highlightthickness=1,
                           highlightbackground=C["border"])
        lang_f.pack(side=tk.RIGHT, padx=4)

        self._lang_btns = {}
        for lang, col in [("TR", C["accent"]), ("EN", C["accent2"])]:
            b = tk.Button(
                lang_f, text=lang,
                bg=C["surface"], fg=C["sub"],
                font=("Consolas", 9, "bold"),
                bd=0, padx=10, pady=4,
                cursor="hand2", relief=tk.FLAT,
                activebackground=col,
                command=lambda l=lang: self._set_lang(l)
            )
            b.pack(side=tk.LEFT)
            self._lang_btns[lang] = b

        self._set_lang("TR")  # varsayılan

        # ── Alt gradient çizgi ─────────────────
        sep = tk.Canvas(nav, height=2, bg=C["nav"], highlightthickness=0)
        sep.pack(side=tk.BOTTOM, fill=tk.X)
        sep.after(150, lambda: self._gradient_line(sep))

        self.refresh_session_nav()

    def _gradient_line(self, canvas):
        w = canvas.winfo_width() or 1260
        c1 = C["accent"].lstrip("#")
        c2 = C["accent2"].lstrip("#")
        r1,g1,b1 = int(c1[0:2],16), int(c1[2:4],16), int(c1[4:6],16)
        r2,g2,b2 = int(c2[0:2],16), int(c2[2:4],16), int(c2[4:6],16)
        for i in range(w):
            t = i / w
            r,g,b = int(r1*(1-t)+r2*t), int(g1*(1-t)+g2*t), int(b1*(1-t)+b2*t)
            canvas.create_line(i, 0, i+1, 2, fill=f"#{r:02x}{g:02x}{b:02x}")

    # ─────────────────────────────────────────
    #  TR/EN DİL GEÇİŞİ
    # ─────────────────────────────────────────
    def _set_lang(self, lang):
        self.lang_var.set(lang)

        # account_manager'a bildir → IG cookie, YT kanal, TTS sesi hepsi degisir
        import account_manager as am
        am.set_active("tr" if lang == "TR" else "en")

        # Buton renklerini guncelle
        for l, b in self._lang_btns.items():
            active = (l == lang)
            col = C["accent"] if l == "TR" else C["accent2"]
            b.config(
                bg=col if active else C["surface"],
                fg="white" if active else C["sub"]
            )

        # TTS ses listesini guncelle
        try:
            voices = am.tts_voices()
            mt = self.montaj_tab
            if hasattr(mt, "_voice_combo"):
                mt._voice_combo.config(values=voices)
                mt.voice_var.set(voices[0])
        except Exception as e:
            pass

        # Saati guncelle - sadece aktif dil saati gozuksun
        try:
            if lang == "TR":
                self.us_row.pack_forget()
                self.tr_row.pack(anchor=tk.E)
            else:
                self.tr_row.pack_forget()
                self.us_row.pack(anchor=tk.E)
        except Exception:
            pass

    def get_cookie_path(self):
        """Aktif dile göre cookie dosyasını döndür."""
        lang = self.lang_var.get()
        candidates = [
            COOKIE_TR if lang == "TR" else COOKIE_EN,
            COOKIE_FILE,
        ]
        for p in candidates:
            if p and __import__("os").path.exists(p):
                return p
        # Hiçbiri yoksa default
        return COOKIE_FILE

    # ─────────────────────────────────────────
    #  SAAT GÜNCELLEMESI
    # ─────────────────────────────────────────
    def _tick_clock(self):
        try:
            tr_t, us_t = _dual_time()
            if self.lang_var.get() == "TR":
                self.tr_clock.config(text=tr_t)
            else:
                self.us_clock.config(text=us_t)
        except Exception:
            pass
        self.root.after(10_000, self._tick_clock)

    # ─────────────────────────────────────────
    #  SEKME YÖNETİMİ
    # ─────────────────────────────────────────
    def show_tab(self, key):
        for tab in self.tabs.values():
            tab.pack_forget()
        self.tabs[key].pack(fill=tk.BOTH, expand=True)
        for k, b in self.nav_btns.items():
            active = (k == key)
            b.config(
                fg=C["text"] if active else C["sub"],
                bg=C["surface"] if active else C["nav"]
            )

    # ─────────────────────────────────────────
    #  SEKMELER ARASI İLETİŞİM
    # ─────────────────────────────────────────
    def refresh_session_nav(self):
        if session_exists():
            age = session_age_hours()
            self.session_lbl.config(
                text=f"● Oturum aktif ({age:.0f}sa)", fg=C["ok"])
        else:
            self.session_lbl.config(text="○ Oturum yok", fg=C["err"])

    def load_to_montaj(self, folder):
        """Klasörden video + SS yükle (ss_data yok)."""
        self.montaj_tab.load_from_folder(folder)
        self.show_tab("montaj")

    def load_to_montaj_with_ss(self, folder, ss_data):
        """
        Otomatik scrape sonrası: video + SS yükle + metin ön doldur.
        ss_data: [(path, metin_str_or_None), ...]
        """
        self.montaj_tab.load_from_ss_data(folder, ss_data)
        self.show_tab("montaj")

    def on_montaj_complete(self, video_path):
        self.yukle_tab.set_video_from_montaj(video_path)
        self.nav_btns["yukle"].config(fg=C["gold"])
        answer = messagebox.askyesno(
            "Montaj Tamamlandı!",
            "final_video.mp4 hazır.\n\n"
            "YouTube'a hemen yüklemek ister misin?"
        )
        if answer:
            self.show_tab("yukle")

    def set_last_output(self, path):
        self.indir_tab.last_lbl.config(text=path)


if __name__ == "__main__":
    App()