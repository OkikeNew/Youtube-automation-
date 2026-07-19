"""
logic_frame.py — 1080×1920 sabit canvas (9:16 Shorts/Reels)
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

CANVAS_W = 1080
CANVAS_H = 1920

# ── Kenar & üst boşluk ───────────────────────
SIDE_PAD  = 30     # sol/sağ
TOP_PAD   = 90     # ↑ bildirim çubuğundan uzak tut (önceki: 28)
BOT_PAD   = 22   # telefon için küçültüldü

# ── Header ───────────────────────────────────
FOTO_SIZE  = 140   # ↑ 2x büyütüldü (önceki: 68)
HEADER_H   = 190   # ↑ büyük foto için yükseklik artırıldı (önceki: 100)
NAME_FONT  = 52    # ↑ kanal adı font (önceki: 28)
HANDLE_FONT = 38   # ↑ @handle font (önceki: 22)

# ── Ayırıcı ──────────────────────────────────
SEP_H = 0   # ayırıcı yok

# ── Başlık ───────────────────────────────────
TITLE_FONT_SZ = 38
TITLE_PAD_V   = 14

# ── Video container ──────────────────────────
# Yanlardan daha fazla boşluk → video biraz küçülür ama 9:16 korunur
VIDEO_SIDE_PAD = 44   # telefon için hafif küçültüldü

# ── Renkler ──────────────────────────────────
THEMES = {
    "white": {
        "bg":        (255, 255, 255),
        "text":      (10,  10,  10),
        "sub":       (100, 100, 100),
        "sep":       (220, 220, 220),
        "header_bg": (250, 250, 250),
        "letterbox": (245, 245, 245),
    },
    "black": {
        "bg":        (12,  12,  12),
        "text":      (240, 240, 240),
        "sub":       (150, 150, 150),
        "sep":       (45,  45,  45),
        "header_bg": (20,  20,  20),
        "letterbox": (25,  25,  25),
    },
}


def _font(size, bold=False):
    candidates = (["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
                  if bold else
                  ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"])
    for n in candidates:
        try:
            return ImageFont.truetype(n, size)
        except:
            pass
    return ImageFont.load_default()


def _title_font(size):
    """Title için Merriweather — yoksa Arial Bold fallback"""
    for n in ["Merriweather_36pt-Bold.ttf", "Merriweather_24pt-Bold.ttf",
              "Merriweather-Bold.ttf", "Merriweather.ttf"]:
        try:
            return ImageFont.truetype(n, size)
        except:
            pass
    # Fallback: Arial Bold
    return _font(size, bold=True)


def _wrap_lines(text, font, max_px):
    dummy = Image.new("RGB", (max_px * 2, 200))
    d = ImageDraw.Draw(dummy)
    words = text.split()
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        bb = d.textbbox((0, 0), test, font=font)
        if (bb[2] - bb[0]) > max_px and cur:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines


def _circle_crop(img, size):
    img = img.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    result.paste(img, mask=mask)
    return result


def _placeholder(d, x, y, size, name, t):
    d.ellipse((x, y, x + size, y + size), fill=(140, 140, 140))
    d.text((x + size // 2, y + size // 2),
           (name[:2].upper() if name else "??"),
           fill=(255, 255, 255),
           font=_font(int(size * 0.32), bold=True), anchor="mm")


def _fit_inside(orig_w, orig_h, max_w, max_h):
    scale = min(max_w / orig_w, max_h / orig_h)
    return int(orig_w * scale), int(orig_h * scale)


def build_canvas(kanal_adi, kanal_handle, kanal_foto_path,
                  baslik, bg_renk="white",
                  video_orig_w=1080, video_orig_h=1920,
                  video_frame_np=None):
    t = THEMES.get(bg_renk, THEMES["white"])
    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), t["bg"])
    d = ImageDraw.Draw(canvas)

    # ── Header arka planı ────────────────────
    d.rectangle((0, 0, CANVAS_W, TOP_PAD + HEADER_H), fill=t["header_bg"])

    # ── Profil fotoğrafı ─────────────────────
    foto_x = 42   # sol kenardan hafif uzaklaştırıldı
    foto_y = TOP_PAD + (HEADER_H - FOTO_SIZE) // 2

    if kanal_foto_path and os.path.exists(kanal_foto_path):
        try:
            foto = _circle_crop(Image.open(kanal_foto_path), FOTO_SIZE)
            canvas.paste(foto, (foto_x, foto_y), foto)
        except:
            _placeholder(d, foto_x, foto_y, FOTO_SIZE, kanal_adi, t)
    else:
        _placeholder(d, foto_x, foto_y, FOTO_SIZE, kanal_adi, t)

    # ── Kanal adı + handle ───────────────────
    tx = foto_x + FOTO_SIZE + 20
    # Dikeyde ortala
    total_text_h = NAME_FONT + 12 + HANDLE_FONT
    ty_name   = foto_y + (FOTO_SIZE - total_text_h) // 2
    ty_handle = ty_name + NAME_FONT + 12

    d.text((tx, ty_name),
           kanal_adi or "Kanal Adı",
           fill=t["text"], font=_font(NAME_FONT, bold=True))
    d.text((tx, ty_handle),
           kanal_handle or "@handle",
           fill=t["sub"], font=_font(HANDLE_FONT))

    # ── Ayırıcı ──────────────────────────────
    sep_y = TOP_PAD + HEADER_H

    # ── Başlık ───────────────────────────────
    cursor_y = sep_y + SEP_H
    title_h = 0

    if TITLE_FONT_SZ > 0 and baslik and baslik.strip():
        title_font  = _title_font(TITLE_FONT_SZ)
        title_lines = _wrap_lines(baslik, title_font,
                                   CANVAS_W - foto_x - 20)
        line_h  = int(TITLE_FONT_SZ * 1.35)
        title_h = len(title_lines) * line_h + TITLE_PAD_V * 2

        ty = cursor_y + TITLE_PAD_V
        for line in title_lines:
            # Sol hizalı — foto_x'ten başla
            d.text((foto_x, ty), line, fill=t["text"], font=title_font)
            ty += line_h

    cursor_y += title_h

    # ── Video container ───────────────────────
    container_y = cursor_y
    container_h = CANVAS_H - cursor_y - BOT_PAD
    container_w = CANVAS_W - VIDEO_SIDE_PAD * 2   # yanlardan daha dar

    # FILL — container'ı tam doldur, gri bant YOK
    disp_w  = container_w
    disp_h  = container_h
    paste_x = VIDEO_SIDE_PAD
    paste_y = container_y

    if video_frame_np is not None:
        vframe = Image.fromarray(video_frame_np).resize(
            (disp_w, disp_h), Image.LANCZOS)
        canvas.paste(vframe, (paste_x, paste_y))
    else:
        d.rectangle(
            (paste_x, paste_y, paste_x + disp_w, paste_y + disp_h),
            fill=(20, 20, 20)
        )
        d.text((paste_x + disp_w // 2, paste_y + disp_h // 2),
               f"{video_orig_w}×{video_orig_h}",
               fill=(130, 130, 130),
               font=_font(36, bold=True), anchor="mm")

    return canvas, paste_x, paste_y, disp_w, disp_h


def apply_frame_to_clip(clip, kanal_adi, kanal_handle, kanal_foto_path,
                          baslik, bg_renk="white"):
    from _moviepy_compat import ImageClip, CompositeVideoClip

    orig_w, orig_h = clip.size

    canvas_pil, paste_x, paste_y, disp_w, disp_h = build_canvas(
        kanal_adi, kanal_handle, kanal_foto_path,
        baslik, bg_renk,
        video_orig_w=orig_w, video_orig_h=orig_h,
        video_frame_np=None
    )

    static_np = np.array(canvas_pil)
    bg_clip = ImageClip(static_np)
    bg_clip = (bg_clip.set_duration(clip.duration)
               if hasattr(bg_clip, 'set_duration')
               else bg_clip.with_duration(clip.duration))

    try:
        resized = clip.resize((disp_w, disp_h))
    except:
        resized = clip.resized((disp_w, disp_h))

    try:
        positioned = resized.set_position((paste_x, paste_y))
    except:
        positioned = resized.with_position((paste_x, paste_y))

    composite = CompositeVideoClip(
        [bg_clip, positioned], size=(CANVAS_W, CANVAS_H))

    if clip.audio:
        try:
            composite = composite.set_audio(clip.audio)
        except:
            composite = composite.with_audio(clip.audio)

    return composite


def preview_frame_image(kanal_adi, kanal_handle, kanal_foto_path,
                         baslik, bg_renk="white",
                         video_orig_w=1080, video_orig_h=1920,
                         video_frame_np=None):
    canvas, _, _, _, _ = build_canvas(
        kanal_adi, kanal_handle, kanal_foto_path,
        baslik, bg_renk, video_orig_w, video_orig_h, video_frame_np)
    return canvas   