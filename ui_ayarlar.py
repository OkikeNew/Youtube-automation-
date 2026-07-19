"""
ui_ayarlar.py — Ayarlar sekmesi
Kanal bilgileri kalıcı olarak kaydedilir (kanal_ayarlari.json)
"""

import os
import json
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk

from config import C, FONT_MONO, FONT_BIG

AYARLAR_FILE = "kanal_ayarlari.json"


def load_ayarlar():
    defaults = {
        "kanal_adi":   "",
        "kanal_handle":"",
        "kanal_foto":  "",
        "bg_renk":     "white",   # white | black
    }
    if os.path.exists(AYARLAR_FILE):
        try:
            saved = json.load(open(AYARLAR_FILE, encoding="utf-8"))
            defaults.update(saved)
        except:
            pass
    return defaults


def save_ayarlar(data):
    json.dump(data, open(AYARLAR_FILE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


class AyarlarTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self._foto_path = ""
        self._foto_img  = None
        self._build()
        self._load()

    def _build(self):
        # ── Kanal Ayarları ────────────────────
        outer = tk.Frame(self, bg=C["surface"],
                         highlightthickness=1, highlightbackground=C["border"])
        outer.pack(fill=tk.BOTH, expand=True, padx=40, pady=30)

        tk.Label(outer, text="⚙  AYARLAR",
                 fg=C["accent"], bg=C["surface"], font=FONT_BIG
                 ).pack(anchor=tk.W, padx=24, pady=(20, 4))
        tk.Frame(outer, bg=C["border"], height=1).pack(fill=tk.X, padx=20, pady=(0, 16))

        # İki kolon
        cols = tk.Frame(outer, bg=C["surface"])
        cols.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        # ── SOL: Kanal Bilgileri ──────────────
        left = tk.Frame(cols, bg=C["card"],
                        highlightthickness=1, highlightbackground=C["border"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=0)

        tk.Label(left, text="KANAL BİLGİLERİ",
                 fg=C["accent"], bg=C["card"],
                 font=("Consolas", 9, "bold")
                 ).pack(anchor=tk.W, padx=16, pady=(14, 6))

        inner = tk.Frame(left, bg=C["card"])
        inner.pack(fill=tk.X, padx=16, pady=(0, 16))

        # Kanal fotoğrafı
        self._lbl(inner, "Kanal Fotoğrafı")
        foto_row = tk.Frame(inner, bg=C["card"])
        foto_row.pack(fill=tk.X, pady=(0, 10))

        self.foto_preview = tk.Label(foto_row, text="Foto yok",
                                      bg=C["surface"], fg=C["sub"],
                                      font=FONT_MONO, width=8, height=4,
                                      cursor="hand2")
        self.foto_preview.pack(side=tk.LEFT, padx=(0, 10))
        self.foto_preview.bind("<Button-1>", lambda e: self._pick_foto())

        btn_col = tk.Frame(foto_row, bg=C["card"])
        btn_col.pack(side=tk.LEFT, anchor=tk.N)
        self._btn(btn_col, "Fotoğraf Seç", self._pick_foto, C["accent"]).pack(fill=tk.X, pady=(0, 4))
        self._btn(btn_col, "Kaldır", self._remove_foto, C["err"]).pack(fill=tk.X)

        # ── YouTube'dan Getir butonu ──────────────
        self._btn(inner, "🔄  YouTube'dan Kanal Bilgisini Getir",
                  self._fetch_from_youtube, C["info"]
                  ).pack(fill=tk.X, pady=(0, 8))

        self.fetch_status_var = tk.StringVar(value="")
        tk.Label(inner, textvariable=self.fetch_status_var,
                 fg=C["sub"], bg=C["card"], font=FONT_MONO,
                 wraplength=260, justify=tk.LEFT
                 ).pack(anchor=tk.W, pady=(0, 6))

        tk.Frame(inner, bg=C["border"], height=1).pack(fill=tk.X, pady=(0, 8))

        # Kanal adı — YouTube'dan dolunca readonly görünür
        self._lbl(inner, "Kanal Adı")
        self.kanal_adi_var = tk.StringVar()
        e = self._entry(inner, self.kanal_adi_var)
        if e: e.config(fg=C["sub"])   # doldurulmamışsa soluk

        # Handle
        self._lbl(inner, "Handle (@...)")
        self.handle_var = tk.StringVar()
        e2 = self._entry(inner, self.handle_var)
        if e2: e2.config(fg=C["sub"])

        # Kaydet
        self._btn(inner, "💾  Kaydet", self._save, C["ok"]).pack(fill=tk.X, pady=(12, 0))

        # ── SAĞ: Montaj Teması ────────────────
        right = tk.Frame(cols, bg=C["card"],
                         highlightthickness=1, highlightbackground=C["border"])
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        tk.Label(right, text="MONTAJ TEMASI",
                 fg=C["accent"], bg=C["card"],
                 font=("Consolas", 9, "bold")
                 ).pack(anchor=tk.W, padx=16, pady=(14, 6))

        rinner = tk.Frame(right, bg=C["card"])
        rinner.pack(fill=tk.X, padx=16, pady=(0, 16))

        self._lbl(rinner, "Arka Plan Rengi")
        self.bg_var = tk.StringVar(value="white")

        for val, label, color in [
            ("white", "⬜  Beyaz (Default)", "#FFFFFF"),
            ("black", "⬛  Siyah",           "#000000"),
        ]:
            rb = tk.Radiobutton(rinner,
                text=label,
                variable=self.bg_var, value=val,
                fg=C["text"], bg=C["card"],
                selectcolor=C["surface"],
                activebackground=C["card"],
                font=FONT_MONO)
            rb.pack(anchor=tk.W, pady=3)

        tk.Frame(rinner, bg=C["border"], height=1).pack(fill=tk.X, pady=10)

        # Önizleme kutusu
        self._lbl(rinner, "Görünüm Önizleme")
        self.preview_box = tk.Canvas(rinner, width=120, height=200,
                                      bg="white", highlightthickness=1,
                                      highlightbackground=C["border"])
        self.preview_box.pack(anchor=tk.W, pady=(4, 8))
        self.bg_var.trace_add("write", lambda *a: self._update_preview())
        self._update_preview()

        self._btn(rinner, "💾  Tema Kaydet", self._save, C["ok"]).pack(fill=tk.X, pady=(8, 0))

        # Bilgi
        tk.Frame(outer, bg=C["border"], height=1).pack(fill=tk.X, padx=20)
        tk.Label(outer,
                 text="  Kanal bilgileri kanal_ayarlari.json dosyasına kaydedilir. "
                      "Montaj sekmesinde 'Çerçeveli Format' seçeneği aktifse kullanılır.",
                 fg=C["sub"], bg=C["surface"], font=FONT_MONO
                 ).pack(anchor=tk.W, padx=20, pady=10)

    def _update_preview(self):
        bg = "white" if self.bg_var.get() == "white" else "black"
        fg = "black" if bg == "white" else "white"
        self.preview_box.config(bg=bg)
        self.preview_box.delete("all")
        # Kanal başlığı mock
        self.preview_box.create_oval(8, 8, 28, 28, fill="#aaa", outline="")
        self.preview_box.create_text(35, 14, text="Kanal Adı",
                                      anchor=tk.W, fill=fg, font=("Consolas", 6, "bold"))
        self.preview_box.create_text(35, 24, text="@handle",
                                      anchor=tk.W, fill="#888", font=("Consolas", 5))
        # Başlık
        self.preview_box.create_text(60, 42, text="Başlık Metni",
                                      fill=fg, font=("Consolas", 6, "bold"))
        # Video alanı
        self.preview_box.create_rectangle(8, 54, 112, 132, fill="#333", outline="")
        self.preview_box.create_text(60, 93, text="VIDEO", fill="white",
                                      font=("Consolas", 7))
        # Yorum SS mock
        self.preview_box.create_rectangle(8, 105, 112, 130, fill="#1a1a1a", outline="")
        self.preview_box.create_text(60, 117, text="Yorum SS",
                                      fill="white", font=("Consolas", 5))

    # ──────────────────────────────────────────
    #  Foto
    # ──────────────────────────────────────────
    def _pick_foto(self):
        path = filedialog.askopenfilename(
            filetypes=[("Resim", "*.png *.jpg *.jpeg *.webp"), ("Hepsi", "*.*")])
        if path:
            self._foto_path = path
            self._show_foto(path)

    def _show_foto(self, path):
        try:
            img = Image.open(path).convert("RGBA")
            img.thumbnail((64, 64))
            tk_img = ImageTk.PhotoImage(img)
            self.foto_preview.config(image=tk_img, text="")
            self.foto_preview._img = tk_img
        except:
            pass

    def _remove_foto(self):
        self._foto_path = ""
        self.foto_preview.config(image="", text="Foto yok")

    # ──────────────────────────────────────────
    #  Load / Save
    # ──────────────────────────────────────────
    def _fetch_from_youtube(self):
        """YouTube API'den kanal adı, handle ve profil fotoğrafını çek."""
        import threading
        self.fetch_status_var.set("⏳ Bağlanıyor...")

        def _run():
            try:
                from logic_youtube import fetch_channel_info
                info = fetch_channel_info(
                    log_fn=lambda msg, tag="": self.after(
                        0, lambda m=msg: self.fetch_status_var.set(m))
                )
                def _apply():
                    self.kanal_adi_var.set(info["kanal_adi"])
                    self.handle_var.set(info["kanal_handle"])
                    if info.get("foto_path"):
                        self._foto_path = info["foto_path"]
                        self._show_foto(info["foto_path"])
                    self.fetch_status_var.set(
                        f"✓ {info['kanal_adi']}  {info['kanal_handle']}")
                    # Otomatik kaydet
                    self._save()
                self.after(0, _apply)
            except Exception as ex:
                self.after(0, lambda: self.fetch_status_var.set(
                    f"✗ Hata: {ex}"))

        threading.Thread(target=_run, daemon=True).start()

    def _load(self):
        d = load_ayarlar()
        self.kanal_adi_var.set(d.get("kanal_adi", ""))
        self.handle_var.set(d.get("kanal_handle", ""))
        self.bg_var.set(d.get("bg_renk", "white"))
        foto = d.get("kanal_foto", "")
        if foto and os.path.exists(foto):
            self._foto_path = foto
            self._show_foto(foto)

    def _save(self):
        data = {
            "kanal_adi":    self.kanal_adi_var.get().strip(),
            "kanal_handle": self.handle_var.get().strip(),
            "kanal_foto":   self._foto_path,
            "bg_renk":      self.bg_var.get(),
        }
        save_ayarlar(data)
        messagebox.showinfo("Kaydedildi", "Ayarlar kaydedildi ✓")

    def get_ayarlar(self):
        return {
            "kanal_adi":    self.kanal_adi_var.get().strip(),
            "kanal_handle": self.handle_var.get().strip(),
            "kanal_foto":   self._foto_path,
            "bg_renk":      self.bg_var.get(),
        }

    # ──────────────────────────────────────────
    #  UI yardımcıları
    # ──────────────────────────────────────────
    def _lbl(self, p, text):
        tk.Label(p, text=text, fg=C["sub"], bg=C["card"],
                 font=("Consolas", 8, "bold")).pack(anchor=tk.W, pady=(6, 1))

    def _entry(self, p, var):
        e = tk.Entry(p, textvariable=var, bg=C["surface"], fg=C["text"],
                     font=FONT_MONO, bd=0, insertbackground=C["text"],
                     highlightthickness=1, highlightbackground=C["border"],
                     highlightcolor=C["accent"])
        e.pack(fill=tk.X, ipady=5, pady=(0, 2))
        return e

    def _btn(self, p, text, cmd, color):
        b = tk.Button(p, text=text, command=cmd,
                      bg=color, fg="white", font=("Consolas", 9, "bold"),
                      bd=0, padx=10, pady=6, cursor="hand2",
                      activebackground=color, relief=tk.FLAT)
        lc = self._lighten(color)
        b.bind("<Enter>", lambda e: b.config(bg=lc))
        b.bind("<Leave>", lambda e: b.config(bg=color))
        return b

    def _lighten(self, h):
        h = h.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"#{min(r+30,255):02x}{min(g+30,255):02x}{min(b+30,255):02x}"