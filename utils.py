"""
utils.py — Genel yardımcı fonksiyonlar
Thumbnail oluşturma, büyütme popup, yorum kartı PNG üretimi
"""

import textwrap
import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageTk
from config import C, FONT_MONO


# ─────────────────────────────────────────────
#  Thumbnail oluştur (SS satırları için)
# ─────────────────────────────────────────────
def mk_thumb(path, w=130, h=72):
    """Verilen görsel dosyasından w×h boyutunda tkinter PhotoImage döndürür."""
    try:
        img = Image.open(path)
        img.thumbnail((w, h))
        bg = Image.new("RGB", (w, h), C["card"])
        off = ((w - img.width) // 2, (h - img.height) // 2)
        bg.paste(img, off)
        return ImageTk.PhotoImage(bg)
    except:
        return None


# ─────────────────────────────────────────────
#  Görüntü büyütme popup
# ─────────────────────────────────────────────
def show_enlarged(root, image_path=None, pil_img=None, title=""):
    """
    Verilen görseli tam ekrana yakın bir Toplevel penceresinde gösterir.
    image_path veya pil_img'den biri verilmeli.
    Tıklayınca kapanır.
    """
    top = tk.Toplevel(root)
    top.title(title or "Görüntü")
    top.configure(bg=C["bg"])
    top.attributes("-topmost", True)

    try:
        img = pil_img if pil_img else Image.open(image_path)
        sw  = root.winfo_screenwidth()
        sh  = root.winfo_screenheight()
        img = img.copy()
        img.thumbnail((sw - 100, sh - 100))
        tk_img = ImageTk.PhotoImage(img)

        lbl = tk.Label(top, image=tk_img, bg=C["bg"], cursor="hand2")
        lbl.image = tk_img
        lbl.pack(padx=10, pady=10)
        lbl.bind("<Button-1>", lambda e: top.destroy())

        tk.Label(top, text="Kapatmak için tıkla",
                 fg=C["sub"], bg=C["bg"], font=FONT_MONO).pack(pady=(0, 8))

        top.geometry(f"+{sw//2 - img.width//2}+{sh//2 - img.height//2}")

    except Exception as ex:
        tk.Label(top, text=f"Görüntü açılamadı:\n{ex}",
                 fg=C["err"], bg=C["bg"], font=FONT_MONO).pack(padx=20, pady=20)


# ─────────────────────────────────────────────
#  Yorum kartı PNG oluştur
# ─────────────────────────────────────────────
def create_comment_card(text, username, like_count, rank, out_path):
    """
    Otomasyon pipeline'ından gelen yorumu görsel kart olarak kaydeder.
    900×200 px, degrade kenarlı, sıra rozeti ile.
    """
    W, H = 900, 200
    img = Image.new("RGB", (W, H), "#0a0a0f")
    d   = ImageDraw.Draw(img)

    # Sol degrade şerit
    for i in range(8):
        d.rectangle([(i, 0), (i + 1, H)], fill=(124 + i * 2, 58 + i, 237 + i))

    # Kart arka planı
    d.rounded_rectangle([(10, 6), (W - 6, H - 6)], radius=12, fill="#1a1a24")

    # Sıra rozeti rengi
    badge = {1: "#F59E0B", 2: "#9CA3AF", 3: "#CD7F32"}.get(rank, "#374151")
    d.ellipse([(22, 16), (58, 52)], fill=badge)

    # Fontlar
    try:
        fb = ImageFont.truetype("arialbd.ttf", 20)
        fu = ImageFont.truetype("arialbd.ttf", 14)
        ft = ImageFont.truetype("arial.ttf",   13)
    except:
        fb = fu = ft = ImageFont.load_default()

    d.text((30, 18),    str(rank),           fill="white",       font=fb)
    d.text((70, 16),    f"@{username}",      fill=C["accent2"],  font=fu)
    d.text((W - 160, 16), f"♥ {like_count}", fill=badge,         font=ft)
    d.line([(70, 40), (W - 16, 40)], fill=C["border"], width=1)
    d.multiline_text((70, 50), textwrap.fill(text, 82),
                     fill=C["text"], font=ft, spacing=5)

    # Alt degrade çizgi
    for i in range(W - 28):
        t = i / (W - 28)
        r = int(124 * (1 - t) + 227 * t)
        g = int(58  * (1 - t) + 58  * t)
        b = int(237 * (1 - t) + 108 * t)
        d.line([(14 + i, H - 12), (15 + i, H - 12)], fill=(r, g, b))

    img.save(out_path, quality=95)