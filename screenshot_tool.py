"""
SS Araci v5 - DPI-aware koordinat duzeltmesi
"""
import os, sys, json, time, threading, argparse
import tkinter as tk
from PIL import ImageGrab, ImageTk, Image
import ctypes

ap = argparse.ArgumentParser()
ap.add_argument("--output", required=True)
ap.add_argument("--signal", required=True)
ap.add_argument("--start",  type=int, default=1)
args = ap.parse_args()

OUTPUT_DIR  = args.output
SIGNAL_FILE = args.signal
ss_count    = args.start
saved_files = []
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── DPI scaling duzeltme ──
# Windows'ta %125, %150 scaling varsa koordinatlar kayiyor.
# SetProcessDPIAware ile gercek piksel koordinatlarini aliyoruz.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
except:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except:
        pass

BG      = "#0d0d0d"
ACCENT  = "#E1306C"
GOLD    = "#F5A623"
SUCCESS = "#2ecc71"
TEXT    = "#F0F0F0"
SUBTEXT = "#888888"


class SSApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("SS Araci")
        self.root.geometry("400x320")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        # Gercek ekran cozunurlugunu al (DPI'dan bagimsiz)
        self.real_w = ctypes.windll.user32.GetSystemMetrics(0)
        self.real_h = ctypes.windll.user32.GetSystemMetrics(1)

        self._build()
        self.root.mainloop()

    def _build(self):
        tk.Label(self.root, text="EKRAN KESICI",
                 fg=TEXT, bg=BG, font=("Courier New", 15, "bold")).pack(pady=(16,2))
        tk.Label(self.root,
                 text=f"Ekran: {self.real_w}x{self.real_h}px  |  S = Alan sec",
                 fg=SUBTEXT, bg=BG, font=("Courier New", 8)).pack()
        tk.Frame(self.root, bg="#333", height=1).pack(fill=tk.X, padx=28, pady=10)

        self.status_var = tk.StringVar(value="Hazir — S tusuna bas veya butona tikla")
        tk.Label(self.root, textvariable=self.status_var,
                 fg=GOLD, bg=BG, font=("Courier New", 9, "bold"),
                 wraplength=360).pack(pady=2)

        self.preview = tk.Label(self.root, bg="#111", width=44, height=7,
                                 text="(onizleme)", fg=SUBTEXT, font=("Courier New", 8))
        self.preview.pack(padx=28, pady=6)
        self.preview._ref = None

        tk.Frame(self.root, bg="#333", height=1).pack(fill=tk.X, padx=28, pady=6)

        bf = tk.Frame(self.root, bg=BG)
        bf.pack()
        self._btn(bf, "Alan Sec [S]", self._start_select, ACCENT).pack(side=tk.LEFT, padx=5)
        self._btn(bf, "Bitti",         self._finish,        SUCCESS).pack(side=tk.LEFT, padx=5)
        self._btn(bf, "Iptal",         self._cancel,        "#555").pack(side=tk.LEFT, padx=5)

        self.count_lbl = tk.Label(self.root, text="Kaydedilen: 0",
                                   fg=SUBTEXT, bg=BG, font=("Courier New", 8))
        self.count_lbl.pack(pady=4)

        self.root.bind("s", lambda e: self._start_select())
        self.root.bind("S", lambda e: self._start_select())
        self.root.bind("<Escape>", lambda e: self._cancel())

    def _btn(self, p, t, c, col):
        return tk.Button(p, text=t, command=c, bg=col, fg="white",
                         font=("Courier New", 9, "bold"), bd=0,
                         padx=12, pady=7, activebackground=col,
                         cursor="hand2", relief=tk.FLAT)

    def _start_select(self):
        self.status_var.set("Overlay aciliyor...")
        self.root.iconify()
        self.root.after(300, self._open_overlay)

    def _open_overlay(self):
        # Cizim icin tek bir tam ekran pencere
        ov = tk.Toplevel()
        ov.overrideredirect(True)
        # Gercek piksel boyutunu kullan
        ov.geometry(f"{self.real_w}x{self.real_h}+0+0")
        ov.attributes("-topmost", True)
        ov.configure(bg="black")
        ov.attributes("-alpha", 0.4)
        ov.config(cursor="crosshair")

        cv = tk.Canvas(ov, bg="black", highlightthickness=0,
                       width=self.real_w, height=self.real_h)
        cv.pack()

        cv.create_text(self.real_w//2, 24,
            text="Surukleyerek alan sec  |  Esc = iptal",
            fill=GOLD, font=("Courier New", 12, "bold"))

        sx = sy = 0

        def press(e):
            nonlocal sx, sy
            # e.x_root = ekran koordinati (DPI'dan etkilenebilir)
            # Bu yuzen winfo_pointerx kullaniyoruz
            sx = ov.winfo_pointerx()
            sy = ov.winfo_pointery()

        def drag(e):
            cx = ov.winfo_pointerx()
            cy = ov.winfo_pointery()
            cv.delete("sel")
            x1,y1 = min(sx,cx), min(sy,cy)
            x2,y2 = max(sx,cx), max(sy,cy)
            # Karanlik maskeler
            cv.create_rectangle(0,0,self.real_w,y1,
                fill="black", outline="", tags="sel")
            cv.create_rectangle(0,y2,self.real_w,self.real_h,
                fill="black", outline="", tags="sel")
            cv.create_rectangle(0,y1,x1,y2,
                fill="black", outline="", tags="sel")
            cv.create_rectangle(x2,y1,self.real_w,y2,
                fill="black", outline="", tags="sel")
            # Serim kutusu
            cv.create_rectangle(x1,y1,x2,y2,
                outline=ACCENT, width=2, dash=(5,3), tags="sel")
            cv.create_text(x1+4, max(y1-16, 40),
                text=f"{x2-x1} x {y2-y1} px",
                fill=GOLD, font=("Courier New", 10, "bold"),
                anchor="w", tags="sel")

        def release(e):
            cx = ov.winfo_pointerx()
            cy = ov.winfo_pointery()
            x1,y1 = min(sx,cx), min(sy,cy)
            x2,y2 = max(sx,cx), max(sy,cy)
            ov.destroy()
            if (x2-x1) < 10 or (y2-y1) < 10:
                self.root.deiconify()
                self.status_var.set("Cok kucuk, tekrar dene.")
                return
            threading.Thread(target=self._capture,
                             args=(x1,y1,x2,y2), daemon=True).start()

        def esc(e=None):
            ov.destroy()
            self.root.deiconify()
            self.status_var.set("Iptal.")

        cv.bind("<ButtonPress-1>",  press)
        cv.bind("<B1-Motion>",       drag)
        cv.bind("<ButtonRelease-1>", release)
        ov.bind("<Escape>",          esc)
        cv.focus_set()

    def _capture(self, x1, y1, x2, y2):
        global ss_count
        # Overlay kapandiktan sonra bekle
        time.sleep(0.5)

        # ImageGrab.grab() gercek piksel koordinatlarini kullanir
        # bbox = (left, top, right, bottom) ekran koordinatlari
        cropped = ImageGrab.grab(bbox=(x1, y1, x2, y2))

        fname = os.path.join(OUTPUT_DIR, f"yorum_ss_{ss_count:02d}.png")
        cropped.save(fname)
        saved_files.append(fname)

        self.root.after(0, lambda: self._update_ui(fname, cropped, x2-x1, y2-y1))

    def _update_ui(self, fname, img, w, h):
        global ss_count
        ss_count += 1
        self.status_var.set(f"Kaydedildi: {os.path.basename(fname)}  ({w}x{h}px)")
        self.count_lbl.config(text=f"Kaydedilen: {len(saved_files)}", fg=SUCCESS)

        thumb = img.copy()
        thumb.thumbnail((360, 110))
        tk_img = ImageTk.PhotoImage(thumb)
        self.preview.config(image=tk_img, text="")
        self.preview._ref = tk_img

        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.configure(bg=SUCCESS)
        self.root.after(200, lambda: self.root.configure(bg=BG))

    def _finish(self):
        sig = {"status": "done", "files": saved_files, "count": len(saved_files)}
        with open(SIGNAL_FILE, "w") as f: json.dump(sig, f)
        self.root.destroy()

    def _cancel(self):
        sig = {"status": "cancelled", "files": saved_files, "count": len(saved_files)}
        with open(SIGNAL_FILE, "w") as f: json.dump(sig, f)
        self.root.destroy()


SSApp()