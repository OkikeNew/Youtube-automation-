"""
ui_yukle.py — YouTube Yükle sekmesi
client_secrets.json klasörde olmalı.
İlk yüklemede tarayıcı açılır → token kaydedilir → bir daha giriş gerekmez.
"""

import os
import time
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from config import C, FONT_MONO
from logic_youtube import upload_video, logout_youtube, token_exists
import account_manager as AM

PRIVACY_OPTIONS = {
    "🔒  Gizli (Private)":        "private",
    "🔗  Listesiz (Unlisted)":    "unlisted",
    "🌍  Herkese Açık (Public)":  "public",
}


class YukleTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app            = app
        self._last_video_id = None

        self.video_path_var = tk.StringVar()
        self.title_var      = tk.StringVar()
        self.privacy_var    = tk.StringVar(value="🌍  Herkese Açık (Public)")
        self.schedule_var   = tk.BooleanVar(value=False)
        self.sched_date_var = tk.StringVar()
        self.sched_time_var = tk.StringVar(value="12:00")

        self.columnconfigure(0, weight=1, minsize=320)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        self._build_left()
        self._build_right()

    # ──────────────────────────────────────────
    #  SOL PANEL
    # ──────────────────────────────────────────
    def _build_left(self):
        left = tk.Frame(self, bg=C["surface"],
                        highlightthickness=1, highlightbackground=C["border"])
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=16)

        # Hesap
        self._sec(left, "GOOGLE HESABI")
        ac = self._card(left)
        self.auth_lbl = tk.Label(ac, text="", fg=C["sub"],
                                  bg=C["card"], font=FONT_MONO)
        self.auth_lbl.pack(anchor=tk.W, pady=(0, 8))
        self._refresh_auth()

        self._btn(ac, "✗ Token Sil (Çıkış Yap)", self._logout, C["err"]).pack(anchor=tk.W)

        tk.Label(ac,
                 text="\nclient_secrets.json klasörde olmalı.\n"
                      "İlk yüklemede 1 kez tarayıcı açılır.\n"
                      "Sonra token kaydedilir, giriş gerekmez.",
                 fg=C["sub"], bg=C["card"], font=FONT_MONO, justify=tk.LEFT
                 ).pack(anchor=tk.W)

        # Video dosyası
        self._sec(left, "VİDEO DOSYASI")
        vc = self._card(left)
        self._lbl(vc, "Yüklenecek .mp4 dosyası")
        vrow = tk.Frame(vc, bg=C["card"])
        vrow.pack(fill=tk.X)
        tk.Entry(vrow, textvariable=self.video_path_var,
                 bg=C["surface"], fg=C["text"], font=FONT_MONO, bd=0,
                 insertbackground=C["text"],
                 highlightthickness=1, highlightbackground=C["border"]
                 ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self._btn(vrow, "...", self._pick_video, C["accent"]
                  ).pack(side=tk.LEFT, padx=(4, 0))

        # Gizlilik
        self._sec(left, "GİZLİLİK")
        gc = self._card(left)
        ttk.Combobox(gc, textvariable=self.privacy_var,
                     values=list(PRIVACY_OPTIONS.keys()),
                     font=FONT_MONO, state="readonly"
                     ).pack(fill=tk.X)

        # Planlayıcı
        self._sec(left, "PLANLAYICI (opsiyonel)")
        pc = self._card(left)
        tk.Checkbutton(pc, text=" Belirli saatte yayınla",
            variable=self.schedule_var,
            fg=C["text"], bg=C["card"], selectcolor=C["surface"],
            activebackground=C["card"], font=("Consolas", 9, "bold"),
            command=self._toggle_schedule
        ).pack(anchor=tk.W, pady=(0, 6))

        self.sched_frame = tk.Frame(pc, bg=C["card"])
        self.sched_frame.pack(fill=tk.X)

        row1 = tk.Frame(self.sched_frame, bg=C["card"])
        row1.pack(fill=tk.X, pady=(0, 4))
        tk.Label(row1, text="Tarih (YYYY-MM-DD):", fg=C["sub"],
                 bg=C["card"], font=FONT_MONO).pack(side=tk.LEFT, padx=(0,8))
        tk.Entry(row1, textvariable=self.sched_date_var,
                 bg=C["surface"], fg=C["text"], font=FONT_MONO, width=12,
                 bd=0, insertbackground=C["text"],
                 highlightthickness=1, highlightbackground=C["border"]
                 ).pack(side=tk.LEFT)

        row2 = tk.Frame(self.sched_frame, bg=C["card"])
        row2.pack(fill=tk.X, pady=(0, 4))
        tk.Label(row2, text="Saat (HH:MM):      ", fg=C["sub"],
                 bg=C["card"], font=FONT_MONO).pack(side=tk.LEFT, padx=(0,8))
        tk.Entry(row2, textvariable=self.sched_time_var,
                 bg=C["surface"], fg=C["text"], font=FONT_MONO, width=8,
                 bd=0, insertbackground=C["text"],
                 highlightthickness=1, highlightbackground=C["border"]
                 ).pack(side=tk.LEFT)

        self.tz_note_lbl = tk.Label(self.sched_frame, text="",
                 fg=C["info"], bg=C["card"], font=FONT_MONO)
        self.tz_note_lbl.pack(anchor=tk.W, pady=(2, 0))
        self._update_tz_note()
        self._toggle_schedule()

        # Durum + progress
        self._sec(left, "DURUM")
        sc = self._card(left)
        self.status_lbl = tk.Label(sc, text="Hazır",
                                    fg=C["sub"], bg=C["card"],
                                    font=("Consolas", 9, "bold"))
        self.status_lbl.pack(anchor=tk.W, pady=(0, 6))

        self.progress = ttk.Progressbar(sc, mode="determinate",
                                         length=260, maximum=100)
        self.progress.pack(fill=tk.X)

        self.link_btn = tk.Button(sc, text="", fg=C["info"],
                                   bg=C["card"], font=FONT_MONO,
                                   bd=0, cursor="hand2", relief=tk.FLAT,
                                   anchor=tk.W)
        self.link_btn.pack(fill=tk.X, pady=(6, 0))

        # Log
        self._sec(left, "LOG")
        lf = tk.Frame(left, bg=C["card"],
                      highlightthickness=1, highlightbackground=C["border"])
        lf.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        self.log_txt = tk.Text(lf, bg="#07070f", fg="#00ff88",
                                font=FONT_MONO, bd=0, padx=8, pady=6,
                                state=tk.DISABLED, height=8, wrap=tk.WORD)
        sb = tk.Scrollbar(lf, command=self.log_txt.yview, bg=C["card"])
        self.log_txt.configure(yscrollcommand=sb.set)
        self.log_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        for tag, col in [("ok", C["ok"]), ("err", C["err"]),
                          ("warn", C["warn"]), ("info", C["info"]), ("dim", C["sub"])]:
            self.log_txt.tag_configure(tag, foreground=col)
        self._log("Hazır.", "dim")

    # ──────────────────────────────────────────
    #  SAĞ PANEL
    # ──────────────────────────────────────────
    def _build_right(self):
        right = tk.Frame(self, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 16), pady=16)

        # Montajdan gelen video banneri (başta gizli)
        self.banner = tk.Frame(right, bg="#0f2a0f",
                                highlightthickness=1, highlightbackground=C["ok"])
        self.banner_lbl = tk.Label(self.banner, text="",
                                    fg=C["ok"], bg="#0f2a0f",
                                    font=("Consolas", 9, "bold"),
                                    anchor=tk.W, padx=14, pady=8)
        self.banner_lbl.pack(fill=tk.X)

        # Başlık
        self._sec(right, "VİDEO BAŞLIĞI  (zorunlu)")
        tc = self._card_r(right)
        tk.Entry(tc, textvariable=self.title_var,
                 bg=C["surface"], fg=C["text"],
                 font=("Consolas", 12), bd=0,
                 insertbackground=C["text"],
                 highlightthickness=1,
                 highlightbackground=C["border"],
                 highlightcolor=C["accent"]
                 ).pack(fill=tk.X, ipady=10)

        # Açıklama
        self._sec(right, "AÇIKLAMA  (opsiyonel)")
        dc = self._card_r(right)
        self.desc_txt = tk.Text(dc, bg=C["surface"], fg=C["text"],
                                 font=FONT_MONO, bd=0, height=10,
                                 insertbackground=C["text"],
                                 highlightthickness=1,
                                 highlightbackground=C["border"],
                                 highlightcolor=C["accent"])
        self.desc_txt.pack(fill=tk.X)

        # Yükle butonu (altta sabit)
        bot = tk.Frame(right, bg=C["bg"])
        bot.pack(fill=tk.X, side=tk.BOTTOM, pady=(10, 0))
        tk.Frame(bot, bg=C["border"], height=1).pack(fill=tk.X, pady=(0, 10))

        self.btn_upload = tk.Button(
            bot, text="▲  YOUTUBE'A YÜKLE",
            bg="#FF0000", fg="white",
            font=("Consolas", 13, "bold"),
            bd=0, padx=28, pady=12,
            cursor="hand2", relief=tk.FLAT,
            command=self._start_upload)
        self.btn_upload.bind("<Enter>", lambda e: self.btn_upload.config(bg="#CC0000"))
        self.btn_upload.bind("<Leave>", lambda e: self.btn_upload.config(bg="#FF0000"))
        self.btn_upload.pack(side=tk.RIGHT)

    # ──────────────────────────────────────────
    #  UI YARDIMCILARI
    # ──────────────────────────────────────────
    def _sec(self, p, text):
        f = tk.Frame(p, bg=p["bg"])
        f.pack(fill=tk.X, padx=14, pady=(10, 2))
        tk.Label(f, text=text, fg=C["accent"], bg=p["bg"],
                 font=("Consolas", 8, "bold")).pack(side=tk.LEFT)

    def _card(self, p):
        outer = tk.Frame(p, bg=C["card"],
                         highlightthickness=1, highlightbackground=C["border"])
        outer.pack(fill=tk.X, padx=14, pady=(0, 6))
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill=tk.X, padx=10, pady=8)
        return inner

    def _card_r(self, p):
        outer = tk.Frame(p, bg=C["card"],
                         highlightthickness=1, highlightbackground=C["border"])
        outer.pack(fill=tk.X, pady=(0, 6))
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill=tk.X, padx=12, pady=10)
        return inner

    def _lbl(self, p, text):
        tk.Label(p, text=text, fg=C["sub"], bg=p["bg"],
                 font=("Consolas", 8, "bold")).pack(anchor=tk.W, pady=(0, 2))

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

    def _log(self, msg, tag=""):
        self.log_txt.config(state=tk.NORMAL)
        self.log_txt.insert(tk.END, f"[{time.strftime('%H:%M:%S')}] {msg}\n", tag)
        self.log_txt.see(tk.END)
        self.log_txt.config(state=tk.DISABLED)

    def _set_status(self, msg, color=None):
        self.status_lbl.config(text=msg, fg=color or C["sub"])

    # ──────────────────────────────────────────
    #  HESAP
    # ──────────────────────────────────────────
    def refresh_account(self):
        """Hesap değişince main.py tarafından çağrılır."""
        self._refresh_auth()
        self._update_tz_note()

    def _toggle_schedule(self):
        if self.schedule_var.get():
            self.sched_frame.pack(fill=tk.X)
            self.privacy_var.set("🌍  Herkese Açık (Public)")
            import datetime, pytz
            now = datetime.datetime.now(self._get_active_tz())
            if not self.sched_date_var.get():
                self.sched_date_var.set(now.strftime("%Y-%m-%d"))
        else:
            self.sched_frame.pack_forget()

    def _get_active_tz(self):
        import pytz
        lang = AM.get_active_info().get("lang", "tr")
        return pytz.timezone("America/New_York") if lang == "en" \
               else pytz.timezone("Europe/Istanbul")

    def _update_tz_note(self, *_):
        lang = AM.get_active_info().get("lang", "tr")
        if lang == "en":
            self.tz_note_lbl.config(text="🕐 Saat dilimi: New York (ET)")
        else:
            self.tz_note_lbl.config(text="🕐 Saat dilimi: İstanbul (TRT, UTC+3)")

    def _refresh_auth(self):
        info = AM.get_active_info()
        if token_exists():
            self.auth_lbl.config(
                text=f"● {info['label']} — token aktif", fg=info["color"])
        else:
            self.auth_lbl.config(
                text=f"○ {info['label']} — token yok, yükle butonuna bas",
                fg=C["warn"])

    def _logout(self):
        logout_youtube()
        self._refresh_auth()
        self._log("Token silindi.", "warn")

    # ──────────────────────────────────────────
    #  MONTAJDAN OTOMATİK
    # ──────────────────────────────────────────
    def set_video_from_montaj(self, video_path):
        self.video_path_var.set(video_path)
        fname = os.path.basename(video_path)
        if not self.title_var.get():
            self.title_var.set(os.path.splitext(fname)[0])
        self.banner_lbl.config(
            text=f"✓  Montajdan video hazır: {fname}   —   başlık gir, yükle!")
        self.banner.pack(fill=tk.X, pady=(0, 8))
        self._log(f"Montajdan video: {fname}", "ok")
        self._refresh_auth()

    # ──────────────────────────────────────────
    #  DOSYA SEÇ
    # ──────────────────────────────────────────
    def _pick_video(self):
        path = filedialog.askopenfilename(
            filetypes=[("Video", "*.mp4 *.mov *.avi *.mkv"), ("Hepsi", "*.*")])
        if path:
            self.video_path_var.set(path)
            if not self.title_var.get():
                self.title_var.set(os.path.splitext(os.path.basename(path))[0])

    # ──────────────────────────────────────────
    #  YÜKLE
    # ──────────────────────────────────────────
    def _start_upload(self):
        vp    = self.video_path_var.get().strip()
        title = self.title_var.get().strip()
        if not vp or not os.path.exists(vp):
            messagebox.showerror("Hata", "Geçerli video dosyası seç!"); return
        if not title:
            messagebox.showerror("Hata", "Başlık zorunlu!"); return
        self.btn_upload.config(state=tk.DISABLED)
        self.progress["value"] = 0
        self.link_btn.config(text="")
        threading.Thread(target=self._do_upload, args=(vp, title), daemon=True).start()

    def _do_upload(self, vp, title):
        try:
            desc    = self.desc_txt.get("1.0", tk.END).strip()
            privacy = PRIVACY_OPTIONS.get(self.privacy_var.get(), "private")

            publish_at = None
            if self.schedule_var.get():
                import datetime, pytz
                date_str = self.sched_date_var.get().strip()
                time_str = self.sched_time_var.get().strip()
                try:
                    tz = self._get_active_tz()
                    local_dt = tz.localize(datetime.datetime.strptime(
                        f"{date_str} {time_str}", "%Y-%m-%d %H:%M"))
                    publish_at = local_dt.astimezone(pytz.utc).strftime(
                        "%Y-%m-%dT%H:%M:%S.000Z")
                    privacy = "private"
                    self._set_status(f"⏰ Planlandı: {date_str} {time_str}", C["info"])
                except ValueError:
                    self.after(0, lambda: messagebox.showerror(
                        "Hata", "Tarih/saat formatı hatalı.\nÖrnek: 2026-03-01 / 14:30"))
                    return
            else:
                self._set_status("Yükleniyor...", C["warn"])

            video_id, yt_url, is_shorts = upload_video(
                video_path  = vp,
                title       = title,
                description = desc,
                privacy     = privacy,
                publish_at  = publish_at,
                log_fn      = self._log,
                progress_fn = lambda pct: self.after(0, lambda p=pct: self._update_progress(p)),
            )

            fmt = "📱 Shorts" if is_shorts else "🖥 Normal"
            self._set_status(f"Tamamlandı! ✓ ({fmt})", C["ok"])
            self.after(0, lambda: self.link_btn.config(
                text=f"▶  {yt_url}",
                command=lambda u=yt_url: webbrowser.open(u)))
            self._refresh_auth()
            messagebox.showinfo("Bitti!", f"Video yüklendi! ({fmt})\n\nID: {video_id}\n{yt_url}")

        except Exception as e:
            self._set_status("Hata!", C["err"])
            self._log(f"HATA: {e}", "err")
            messagebox.showerror("Yükleme Hatası", str(e))
        finally:
            self.after(0, lambda: self.btn_upload.config(state=tk.NORMAL))

    def _update_progress(self, pct):
        self.progress["value"] = pct
        self._set_status(f"Yükleniyor... %{pct}", C["warn"])