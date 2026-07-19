from _moviepy_compat import VideoFileClip, ImageClip, AudioFileClip, CompositeVideoClip, concatenate_videoclips
"""
ui_montaj.py — Montaj sekmesi
Video seçimi, SS listesi, TTS metin, freeze time, çerçeve format, önizleme, render.
"""

import os
import glob
import re
import time
import unicodedata
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk

from config import C, FONT_MONO, FONT_TITLE, TTS_VOICES
from utils import mk_thumb, show_enlarged
from logic_montaj import render_video, render_preview


# ── Emoji / sembol temizleyici ──────────────────
def _clean_text(text: str) -> str:
    """Metinden emoji, noktalama ve sembol temizle; TTS için hazırla."""
    if not text:
        return ""
    result = []
    for ch in text:
        cat = unicodedata.category(ch)
        # L=harf, N=rakam, Z=boşluk → koru
        if cat.startswith(("L", "N", "Z")):
            result.append(ch)
        else:
            result.append(" ")
    cleaned = " ".join("".join(result).split())
    return cleaned


class MontajTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app      = app
        self.ss_rows  = []
        self.video_path = tk.StringVar()
        import account_manager as _am
        self.voice_var  = tk.StringVar(value=_am.tts_voices()[0])
        self.frame_var  = tk.BooleanVar(value=True)
        self.baslik_var = tk.StringVar()

        self._preview_pil  = None
        self._preview_path = None

        self.columnconfigure(0, weight=0, minsize=255)
        self.columnconfigure(1, weight=1)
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
        left.grid(row=0, column=0, sticky="nsew",
                  padx=(16, 8), pady=16)

        # Video
        self._sec(left, "VİDEO")
        vc = self._card(left)
        self.video_thumb = tk.Label(vc, bg=C["surface"],
                                     width=18, height=7,
                                     text="Video yok\n(tıkla seç)",
                                     fg=C["sub"], font=FONT_MONO,
                                     cursor="hand2")
        self.video_thumb.pack(pady=4)
        self.video_thumb.bind("<Button-1>", self._click_thumb)

        self._lbl(vc, "Video dosyası")
        vrow = tk.Frame(vc, bg=C["card"])
        vrow.pack(fill=tk.X)
        tk.Entry(vrow, textvariable=self.video_path,
                 bg=C["surface"], fg=C["text"],
                 font=FONT_MONO, bd=0,
                 insertbackground=C["text"],
                 highlightthickness=1,
                 highlightbackground=C["border"],
                 width=14
                 ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self._btn(vrow, "...", self._pick_video, C["accent"]
                  ).pack(side=tk.LEFT, padx=(4, 0))

        # Bilgi
        self._sec(left, "VİDEO BİLGİSİ")
        ic = self._card(left)
        self.vidinfo_var = tk.StringVar(value="—\n—\n—")
        tk.Label(ic, textvariable=self.vidinfo_var,
                 fg=C["sub"], bg=C["card"],
                 font=FONT_MONO, justify=tk.LEFT).pack(anchor=tk.W)

        # TTS Sesi
        self._sec(left, "TTS SESİ")
        sc = self._card(left)
        import account_manager as _am
        self._voice_combo = ttk.Combobox(sc, textvariable=self.voice_var,
                     values=_am.tts_voices(), font=FONT_MONO,
                     state="readonly")
        self._voice_combo.pack(fill=tk.X, pady=(0, 4))

        # Çerçeve Format
        self._sec(left, "ÇERÇEVE FORMAT")
        fc = self._card(left)
        tk.Checkbutton(fc,
                       text=" Çerçeveli Format (9:16)",
                       variable=self.frame_var,
                       fg=C["text"], bg=C["card"],
                       selectcolor=C["surface"],
                       activebackground=C["card"],
                       font=("Consolas", 9, "bold"),
                       command=self._toggle_frame
                       ).pack(anchor=tk.W)

        self.renk_frame = tk.Frame(fc, bg=C["card"])
        self.bg_renk_var = tk.StringVar(value="white")
        for val, label in [("white", "⬜ Beyaz"), ("black", "⬛ Siyah")]:
            tk.Radiobutton(self.renk_frame, text=label,
                           variable=self.bg_renk_var, value=val,
                           fg=C["sub"], bg=C["card"],
                           selectcolor=C["surface"],
                           activebackground=C["card"],
                           font=FONT_MONO
                           ).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(fc,
                 text="Kanal bilgileri Ayarlar\nsekmesinden değiştir.",
                 fg=C["sub"], bg=C["card"],
                 font=("Consolas", 7),
                 justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        # Önizleme
        self._sec(left, "ÖNİZLEME")
        pc = self._card(left)
        self.preview_lbl = tk.Label(pc, bg=C["surface"],
                                     width=18, height=6,
                                     text="(önizleme)", fg=C["sub"],
                                     font=FONT_MONO, cursor="hand2")
        self.preview_lbl.pack(pady=4)
        self.preview_lbl.bind("<Button-1>", lambda e: self._open_preview())
        self._btn(pc, "⊙ Önizle (~5sn render)",
                  self._start_preview, C["accent2"]
                  ).pack(fill=tk.X, pady=(4, 0))

    def _toggle_frame(self):
        if self.frame_var.get():
            self.renk_frame.pack(anchor=tk.W, pady=(6, 0))
        else:
            self.renk_frame.pack_forget()

    # ─────────────────────────────────────────
    #  SAĞ PANEL
    # ─────────────────────────────────────────
    def _build_right(self):
        right = tk.Frame(self, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew",
                   padx=(8, 16), pady=16)

        # Başlık alanı
        bc = tk.Frame(right, bg=C["card"],
                      highlightthickness=1,
                      highlightbackground=C["border"])
        bc.pack(fill=tk.X, pady=(0, 6))
        bi = tk.Frame(bc, bg=C["card"])
        bi.pack(fill=tk.X, padx=10, pady=8)
        brow = tk.Frame(bi, bg=C["card"])
        brow.pack(fill=tk.X)
        tk.Label(brow, text="📝 VİDEO BAŞLIĞI",
                 fg=C["accent2"], bg=C["card"],
                 font=("Consolas", 8, "bold")).pack(side=tk.LEFT)
        tk.Label(brow, text="  (çerçeveli formatta üstte gösterilir)",
                 fg=C["sub"], bg=C["card"],
                 font=("Consolas", 7)).pack(side=tk.LEFT)
        tk.Entry(bi, textvariable=self.baslik_var,
                 bg=C["surface"], fg=C["text"],
                 font=("Consolas", 11, "bold"), bd=0,
                 insertbackground=C["text"],
                 highlightthickness=1,
                 highlightbackground=C["border"],
                 highlightcolor=C["accent2"]
                 ).pack(fill=tk.X, ipady=7, pady=(4, 0))

        # SS listesi başlığı
        top = tk.Frame(right, bg=C["bg"])
        top.pack(fill=tk.X, pady=(2, 6))
        tk.Label(top, text="YORUM SS'LERİ",
                 fg=C["accent"], bg=C["bg"],
                 font=FONT_TITLE).pack(side=tk.LEFT)
        count_f = tk.Frame(top, bg=C["bg"])
        count_f.pack(side=tk.LEFT, padx=8)
        self.count_lbl = tk.Label(count_f, text="",
                                   fg=C["sub"], bg=C["bg"],
                                   font=FONT_MONO)
        self.count_lbl.pack()
        self._btn(top, "+ SS Ekle", self._add_manually, C["accent2"]
                  ).pack(side=tk.RIGHT)

        # Scrollable SS listesi
        outer = tk.Frame(right, bg=C["card"],
                         highlightthickness=1,
                         highlightbackground=C["border"])
        outer.pack(fill=tk.BOTH, expand=True)

        cv  = tk.Canvas(outer, bg=C["card"], highlightthickness=0)
        vsb = tk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.ss_inner = tk.Frame(cv, bg=C["card"])
        self._ss_win  = cv.create_window((0, 0),
                                          window=self.ss_inner,
                                          anchor="nw")
        self.ss_inner.bind("<Configure>",
            lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>",
            lambda e: cv.itemconfig(self._ss_win, width=e.width))
        cv.bind_all("<MouseWheel>",
            lambda e: cv.yview_scroll(int(-1 * (e.delta / 120)), "units"))
        self._cv = cv

        self.empty_lbl = tk.Label(
            self.ss_inner,
            text="Henüz SS yok.\nİndir sekmesinden video+SS indir\nveya '+ SS Ekle' kullan.",
            fg=C["sub"], bg=C["card"],
            font=FONT_MONO, justify=tk.CENTER)
        self.empty_lbl.pack(pady=50)

        # Alt — Render butonu
        bot = tk.Frame(right, bg=C["bg"])
        bot.pack(fill=tk.X, pady=(8, 0))
        self.montaj_prog = ttk.Progressbar(bot, mode="indeterminate", length=380)
        s = ttk.Style()
        s.theme_use("default")
        s.configure("TProgressbar",
                     troughcolor=C["card"],
                     background=C["accent"],
                     thickness=3)
        self.montaj_prog.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_montaj = tk.Button(bot, text="▶  EDİTLE",
                                     bg=C["accent"], fg="white",
                                     font=("Consolas", 13, "bold"),
                                     bd=0, padx=28, pady=10,
                                     cursor="hand2", relief=tk.FLAT,
                                     command=self._start_montaj)
        self.btn_montaj.bind("<Enter>",
            lambda e: self.btn_montaj.config(bg=C["accent2"]))
        self.btn_montaj.bind("<Leave>",
            lambda e: self.btn_montaj.config(bg=C["accent"]))
        self.btn_montaj.pack(side=tk.RIGHT)

    # ─────────────────────────────────────────
    #  UI YARDIMCILARI
    # ─────────────────────────────────────────
    def _sec(self, p, text):
        f = tk.Frame(p, bg=p["bg"])
        f.pack(fill=tk.X, padx=14, pady=(10, 2))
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

    def _btn(self, p, text, cmd, color):
        b = tk.Button(p, text=text, command=cmd,
                      bg=color, fg="white",
                      font=("Consolas", 9, "bold"),
                      bd=0, padx=10, pady=6,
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

    def _update_count(self):
        n = len(self.ss_rows)
        self.count_lbl.config(
            text=f"({n} SS)" if n else "",
            fg=C["accent2"] if n else C["sub"]
        )

    # ─────────────────────────────────────────
    #  Çerçeve ayarları
    # ─────────────────────────────────────────
    def _get_frame_ayarlari(self):
        if not self.frame_var.get():
            return None
        from ui_ayarlar import load_ayarlar
        ayarlar = load_ayarlar()
        return {
            "kanal_adi":    ayarlar.get("kanal_adi", ""),
            "kanal_handle": ayarlar.get("kanal_handle", ""),
            "kanal_foto":   ayarlar.get("kanal_foto", ""),
            "bg_renk":      self.bg_renk_var.get(),
            "baslik":       self.baslik_var.get().strip(),
        }

    # ─────────────────────────────────────────
    #  VİDEO SEÇ
    # ─────────────────────────────────────────
    def _pick_video(self):
        path = filedialog.askopenfilename(
            filetypes=[("Video", "*.mp4 *.mov *.avi *.mkv"),
                       ("Hepsi", "*.*")])
        if path:
            self.video_path.set(path)
            self._update_info(path)
            self._update_thumb(path)

    def _update_info(self, vp):
        try:
            clip = VideoFileClip(vp)
            W, H = clip.size
            self.vidinfo_var.set(
                f"Boyut: {W}×{H}\nSüre:  {clip.duration:.1f}sn\nFPS:   {clip.fps}")
            clip.close()
        except Exception:
            self.vidinfo_var.set("Süre: ?\nBoyut: ?")

    def _update_thumb(self, vp):
        try:
            clip  = VideoFileClip(vp)
            frame = clip.get_frame(min(1.0, clip.duration / 2))
            clip.close()
            img = Image.fromarray(frame)
            img.thumbnail((180, 100))
            tk_img = ImageTk.PhotoImage(img)
            self.video_thumb.config(image=tk_img, text="")
            self.video_thumb._img = tk_img
        except Exception:
            pass

    def _click_thumb(self, event=None):
        vp = self.video_path.get().strip()
        if vp and os.path.exists(vp):
            try:
                clip  = VideoFileClip(vp)
                frame = clip.get_frame(min(1.0, clip.duration / 2))
                clip.close()
                show_enlarged(self.master, pil_img=Image.fromarray(frame),
                              title="Video")
            except Exception:
                pass

    def _get_duration(self):
        vp = self.video_path.get().strip()
        if not vp or not os.path.exists(vp):
            return None
        try:
            clip = VideoFileClip(vp)
            d = clip.duration
            clip.close()
            return d
        except Exception:
            return None

    # ─────────────────────────────────────────
    #  SS SATIRLARI — YÜKLE
    # ─────────────────────────────────────────
    def load_from_folder(self, folder):
        """Klasörden video + SS yükle (metin yok)."""
        self._load_video_from_folder(folder)
        ss_files = sorted(glob.glob(os.path.join(folder, "yorum_ss_*.png")))
        ss_files += sorted(glob.glob(os.path.join(folder, "yorum_ss_*.mp4")))
        ss_files = sorted(set(ss_files))
        if not ss_files:
            return
        self.clear_rows()
        dur    = self._get_duration() or 30
        n      = len(ss_files)
        bosluk = dur * 0.1
        aralik = (dur - 2 * bosluk) / max(n - 1, 1)
        for i, ss in enumerate(ss_files):
            t = round(bosluk + i * aralik, 1)
            self.add_row(ss, t, metin="")

    def load_from_ss_data(self, folder, ss_data):
        """
        Otomatik akıştan gelen ss_data ile yükle.
        ss_data: [(path, metin_str_or_None), ...]
        Metin varsa TTS alanına doldurulur.
        Metin yoksa (GIF/resim) alan devre dışı bırakılır.
        """
        self._load_video_from_folder(folder)

        # comments/ alt klasöründe SS'ler, yoksa doğrudan folder'da
        all_paths = [p for p, _ in ss_data]
        if not all_paths:
            return

        self.clear_rows()
        dur    = self._get_duration() or 30
        n      = len(all_paths)
        bosluk = dur * 0.1
        aralik = (dur - 2 * bosluk) / max(n - 1, 1)

        for i, (ss_path, metin) in enumerate(ss_data):
            t = round(bosluk + i * aralik, 1)
            # Metin: scrape'ten gelen temiz metin veya boş string
            metin_str = metin if metin else ""
            is_media  = (metin is None)  # None → GIF/resim → TTS yok
            self.add_row(ss_path, t, metin=metin_str, is_media=is_media)

    def _load_video_from_folder(self, folder):
        """Klasördeki video dosyasını seç ve güncelle."""
        # comments/ alt klasörü hariç, üst klasörde video ara
        candidates = []
        for ext in ["*.mp4", "*.mov", "*.avi"]:
            candidates += glob.glob(os.path.join(folder, ext))
        # comments alt klasörünü filtrele
        candidates = [c for c in candidates
                      if "comments" not in c.replace("\\", "/")]
        if candidates:
            vp = sorted(candidates)[0]
            self.video_path.set(vp)
            self._update_info(vp)
            self._update_thumb(vp)

    def clear_rows(self):
        for w in self.ss_inner.winfo_children():
            w.destroy()
        self.ss_rows.clear()
        self.empty_lbl = tk.Label(
            self.ss_inner,
            text="Henüz SS yok.",
            fg=C["sub"], bg=C["card"],
            font=FONT_MONO, justify=tk.CENTER)
        self.empty_lbl.pack(pady=30)
        self._update_count()

    def _add_manually(self):
        paths = filedialog.askopenfilenames(
            title="SS seç",
            filetypes=[("PNG/MP4", "*.png *.mp4"),
                       ("Hepsi", "*.*")])
        dur = self._get_duration() or 30
        for path in paths:
            self.add_row(path, round(dur * 0.4, 1), metin="")

    def add_row(self, ss_path, default_time, metin="", is_media=False):
        """
        SS satırı ekle.
        metin     : ön doldurulacak metin (opsiyonel)
        is_media  : True → GIF/resim, metin alanı gri + devre dışı
        """
        if hasattr(self, "empty_lbl") and self.empty_lbl and \
                self.empty_lbl.winfo_exists():
            self.empty_lbl.pack_forget()

        # ── Satır çerçevesi ─────────────────
        row_frame = tk.Frame(self.ss_inner, bg=C["surface"],
                              highlightthickness=1,
                              highlightbackground=C["border"])
        row_frame.pack(fill=tk.X, padx=8, pady=3)

        # ── Thumbnail ───────────────────────
        # MP4 dosyası için ilk kare
        thumb = None
        if ss_path.endswith(".mp4"):
            try:
                clip  = VideoFileClip(ss_path)
                frame = clip.get_frame(0)
                clip.close()
                pil = Image.fromarray(frame)
                pil.thumbnail((130, 65))
                thumb = ImageTk.PhotoImage(pil)
            except Exception:
                thumb = None
        else:
            thumb = mk_thumb(ss_path, 130, 65)

        th_lbl = tk.Label(row_frame, image=thumb, bg=C["surface"],
                           cursor="hand2")
        if thumb:
            th_lbl.image = thumb
        else:
            th_lbl.config(text="🎬" if ss_path.endswith(".mp4") else "?",
                          fg=C["sub"], width=14, height=4,
                          font=("Consolas", 14))
        th_lbl.pack(side=tk.LEFT, padx=6, pady=6)
        th_lbl.bind("<Button-1>",
            lambda e, p=ss_path: show_enlarged(self.master, image_path=p))

        # ── Sağ içerik ──────────────────────
        right = tk.Frame(row_frame, bg=C["surface"])
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=6)

        # Dosya adı + tip etiketi
        top_row = tk.Frame(right, bg=C["surface"])
        top_row.pack(fill=tk.X)
        tk.Label(top_row, text=os.path.basename(ss_path),
                 fg=C["sub"], bg=C["surface"],
                 font=("Consolas", 7)).pack(side=tk.LEFT)

        if is_media:
            tip_text = "🎬 GIF/Resim"
            tip_color = C["accent2"]
        else:
            tip_text  = "💬 Metin"
            tip_color = C["ok"]
        tk.Label(top_row, text=tip_text, fg=tip_color, bg=C["surface"],
                 font=("Consolas", 7, "bold")).pack(side=tk.RIGHT, padx=4)

        # Metin alanı
        tk.Label(right,
                 text="Seslendirilecek metin:" if not is_media
                      else "Metin yok (GIF/resim — TTS atlanır):",
                 fg=C["text"] if not is_media else C["sub"],
                 bg=C["surface"],
                 font=("Consolas", 8, "bold")).pack(anchor=tk.W, pady=(4, 1))

        metin_var = tk.StringVar(value=metin)
        metin_entry = tk.Entry(right, textvariable=metin_var,
                                bg=C["card"] if not is_media else C["surface"],
                                fg=C["text"] if not is_media else C["sub"],
                                insertbackground=C["text"],
                                font=FONT_MONO, bd=0,
                                highlightthickness=1,
                                highlightbackground=C["border"],
                                highlightcolor=C["accent"])
        metin_entry.pack(fill=tk.X, ipady=5)
        if is_media:
            metin_entry.config(state=tk.DISABLED)

        # ── Freeze (kaçıncı saniye) ─────────
        zrow = tk.Frame(right, bg=C["surface"])
        zrow.pack(fill=tk.X, pady=(5, 0))

        tk.Label(zrow,
                 text="⏱ Videoda kaçıncı saniyeye koy:",
                 fg=C["sub"], bg=C["surface"],
                 font=FONT_MONO).pack(side=tk.LEFT)

        zaman_var = tk.StringVar(value=str(default_time))
        freeze_entry = tk.Entry(zrow, textvariable=zaman_var,
                                 bg=C["card"], fg=C["gold"],
                                 font=("Consolas", 9, "bold"),
                                 bd=0, width=6,
                                 highlightthickness=1,
                                 highlightbackground=C["border"],
                                 insertbackground=C["gold"])
        freeze_entry.pack(side=tk.LEFT, padx=(6, 0), ipady=4)
        tk.Label(zrow, text="sn", fg=C["gold"],
                 bg=C["surface"], font=("Consolas", 9, "bold")
                 ).pack(side=tk.LEFT, padx=(3, 0))

        # ── Sil butonu ──────────────────────
        row_data = {
            "path":     ss_path,
            "metin":    metin_var,
            "zaman":    zaman_var,
            "frame":    row_frame,
            "is_media": is_media,
        }
        tk.Button(row_frame, text="✕",
                  command=lambda d=row_data: self._delete_row(d),
                  bg=C["err"], fg="white",
                  font=("Consolas", 9, "bold"),
                  bd=0, padx=6, pady=6,
                  cursor="hand2", relief=tk.FLAT
                  ).pack(side=tk.RIGHT, padx=6, pady=6)

        self.ss_rows.append(row_data)
        self._update_count()

    def _delete_row(self, data):
        try:
            data["frame"].destroy()
        except Exception:
            pass
        if data in self.ss_rows:
            self.ss_rows.remove(data)
        self._update_count()

    # ─────────────────────────────────────────
    #  ÖNİZLEME
    # ─────────────────────────────────────────
    def _start_preview(self):
        vp = self.video_path.get().strip()
        if not vp or not os.path.exists(vp):
            messagebox.showwarning("Uyarı", "Önce video seç")
            return
        if not self.ss_rows:
            messagebox.showwarning("Uyarı", "SS yok")
            return
        self.preview_lbl.config(text="Render\nediliyor...", image="")
        threading.Thread(target=self._do_preview, daemon=True).start()

    def _do_preview(self):
        try:
            # Media olmayan ilk satırı bul
            first = next(
                (r for r in self.ss_rows if not r["is_media"]),
                self.ss_rows[0]
            )
            out_path = os.path.join(tempfile.gettempdir(), "preview_out.mp4")
            first_row = {
                "path":  first["path"],
                "metin": first["metin"].get().strip() or "Örnek yorum",
                "zaman": float(first["zaman"].get() or 0),
            }
            fa = self._get_frame_ayarlari()
            render_preview(
                self.video_path.get().strip(),
                first_row,
                self.voice_var.get(),
                out_path,
                frame_ayarlari=fa
            )
            clip  = VideoFileClip(out_path)
            frame = clip.get_frame(clip.duration / 2)
            clip.close()
            pil = Image.fromarray(frame)
            self._preview_pil  = pil
            self._preview_path = out_path
            if fa:
                tw, th = 80, 142
            else:
                tw = 180
                clip2 = VideoFileClip(self.video_path.get())
                th = int(180 * clip2.size[1] / clip2.size[0])
                clip2.close()
            tk_img = ImageTk.PhotoImage(pil.resize((tw, th)))
            self.after(0, lambda: self._set_preview(tk_img))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Önizleme Hatası", str(e)))
            self.after(0, lambda: self.preview_lbl.config(text="(önizleme)"))

    def _set_preview(self, tk_img):
        self.preview_lbl.config(image=tk_img, text="")
        self.preview_lbl._img = tk_img

    def _open_preview(self):
        if self._preview_path and os.path.exists(self._preview_path):
            try:
                os.startfile(self._preview_path)
                return
            except Exception:
                pass
        if self._preview_pil:
            show_enlarged(self.master, pil_img=self._preview_pil,
                          title="Önizleme")

    # ─────────────────────────────────────────
    #  MONTAJLA
    # ─────────────────────────────────────────
    def _start_montaj(self):
        if not self.ss_rows:
            messagebox.showerror("Hata", "SS yok!")
            return
        vp = self.video_path.get().strip()
        if not vp or not os.path.exists(vp):
            messagebox.showerror("Hata", "Video seç!")
            return
        # Metin kontrolü: sadece metin yorumlar için zorunlu
        for r in self.ss_rows:
            if not r["is_media"] and not r["metin"].get().strip():
                messagebox.showerror(
                    "Hata",
                    "Metin yorumların TTS alanlarını doldur!\n"
                    "(GIF/resim yorumlar için gerekli değil)"
                )
                return
        if self.frame_var.get() and not self.baslik_var.get().strip():
            messagebox.showwarning(
                "Uyarı",
                "Çerçeveli format açık ama başlık boş.\n"
                "Başlık ekle veya çerçeveyi kapat."
            )
            return

        self.btn_montaj.config(state=tk.DISABLED)
        self.montaj_prog.start(12)
        threading.Thread(target=self._do_montaj, daemon=True).start()

    def _do_montaj(self):
        try:
            vp      = self.video_path.get().strip()
            out_dir = os.path.join(
                os.path.dirname(vp),
                f"montaj_{time.strftime('%H%M%S')}"
            )
            os.makedirs(out_dir, exist_ok=True)

            rows = []
            for r in self.ss_rows:
                rows.append({
                    "path":     r["path"],
                    "metin":    r["metin"].get().strip(),
                    "zaman":    float(r["zaman"].get() or 0),
                    "is_media": r["is_media"],
                })

            fa = self._get_frame_ayarlari()
            out_vid = render_video(
                vp, rows, self.voice_var.get(), out_dir,
                frame_ayarlari=fa,
                on_complete=lambda p: self.app.on_montaj_complete(p)
            )
            self.after(0, lambda: self.app.set_last_output(out_dir))
            fmt = "9:16 Çerçeveli" if fa else "Normal"
            messagebox.showinfo(
                "Bitti!",
                f"Montaj tamamlandı! ({fmt})\n\n{out_vid}"
            )
        except Exception as e:
            messagebox.showerror("Hata", str(e))
        finally:
            self.after(0, lambda: self.btn_montaj.config(state=tk.NORMAL))
            self.after(0, self.montaj_prog.stop)