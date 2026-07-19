"""
logic_montaj.py — Montaj pipeline (moviepy v1+v2, çerçeve desteği)
"""

import os
import asyncio
import warnings
warnings.filterwarnings("ignore")

from _moviepy_compat import (
    VideoFileClip, ImageClip, AudioFileClip,
    CompositeVideoClip, concatenate_videoclips,
)


# ─────────────────────────────────────────────
#  TTS
# ─────────────────────────────────────────────
async def _tts_async(text, voice, out_path):
    import edge_tts
    await edge_tts.Communicate(text, voice).save(out_path)

def make_tts(text, voice, out_path):
    asyncio.run(_tts_async(text, voice, out_path))

def tts_duration(mp3_path, trim=0.5):
    clip = AudioFileClip(mp3_path)
    dur  = max(0.3, clip.duration - trim)
    clip.close()
    return dur


# ─────────────────────────────────────────────
#  moviepy v1/v2 uyumlu yardımcılar
# ─────────────────────────────────────────────
def _freeze(video, t, duration):
    import numpy as np
    frame = video.get_frame(min(t, video.duration - 0.05))
    c = ImageClip(frame)
    return c.set_duration(duration) if hasattr(c, 'set_duration') else c.with_duration(duration)

def _dur(c, d):
    return c.set_duration(d) if hasattr(c, 'set_duration') else c.with_duration(d)

def _pos(c, p):
    return c.set_position(p) if hasattr(c, 'set_position') else c.with_position(p)

def _audio(c, a):
    return c.set_audio(a) if hasattr(c, 'set_audio') else c.with_audio(a)

def _sub(c, t1, t2):
    return c.subclip(t1, t2) if hasattr(c, 'subclip') else c.subclipped(t1, t2)

def _load_ss_clip(path: str, fallback_dur: float):
    """
    PNG/JPG  → ImageClip (fallback_dur kadar göster)
    MP4(GIF) → VideoFileClip, gerekirse loop yap
    """
    ext = os.path.splitext(path)[1].lower()
    if ext in (".mp4", ".mov", ".webm"):
        clip = VideoFileClip(path)
        if clip.duration < fallback_dur:
            from moviepy import vfx
            clip = clip.with_effects([vfx.Loop(n=999)]).subclip(0, fallback_dur)
        else:
            clip = clip.subclip(0, min(clip.duration, fallback_dur))
        return clip
    else:
        return _dur(ImageClip(path), fallback_dur)


def _resize(c, w):
    return c.resize(width=w) if hasattr(c, 'resize') else c.resized(width=w)


# ─────────────────────────────────────────────
#  Ana render
# ─────────────────────────────────────────────
def render_video(video_path, ss_rows, voice, out_dir,
                 log_fn=None, on_complete=None,
                 frame_ayarlari=None):
    """
    frame_ayarlari: None → normal render
                    dict  → çerçeveli format
                    {
                      "kanal_adi": str,
                      "kanal_handle": str,
                      "kanal_foto": str (path),
                      "bg_renk": "white"|"black",
                      "baslik": str,
                    }
    """
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)

    tts_dir = os.path.join(out_dir, "_tts")
    os.makedirs(tts_dir, exist_ok=True)
    out_vid = os.path.join(out_dir, "final_video.mp4")

    rows_sorted = sorted(ss_rows, key=lambda r: float(r["zaman"]))

    # TTS
    log("TTS sesleri üretiliyor...", "warn")
    tts_paths, tts_durs = [], []
    for i, row in enumerate(rows_sorted):
        metin = (row.get("metin") or "").strip()
        mp3 = os.path.join(tts_dir, f"tts_{i+1:02d}.mp3")
        if metin:
            log(f"  [{i+1}] {metin[:50]}", "dim")
            make_tts(metin, voice, mp3)
            tts_paths.append(mp3)
            tts_durs.append(tts_duration(mp3))
        else:
            # GIF/Resim - TTS yok, sessiz 2.5sn
            tts_paths.append(None)
            tts_durs.append(2.5)
            log(f"  [{i+1}] GIF/Resim — TTS atlandi", "dim")
    log("TTS tamamlandı ✓", "ok")

    video  = VideoFileClip(video_path)
    W, H   = video.size
    SS_W   = int(W * 0.88)
    parcalar = []
    prev_t   = 0.0

    for row, tts_path, tts_dur in zip(rows_sorted, tts_paths, tts_durs):
        freeze_t = float(row["zaman"])
        freeze_t = max(prev_t + 0.1, min(freeze_t, video.duration - 1.0))

        if freeze_t > prev_t + 0.05:
            parcalar.append(_sub(video, prev_t, freeze_t))

        frozen  = _freeze(video, freeze_t, tts_dur)
        ss_img  = _load_ss_clip(row["path"], tts_dur)
        ss_img  = _resize(ss_img, SS_W)
        ss_clip = _pos(ss_img, ("center", H - ss_img.size[1] - 180))
        composite = CompositeVideoClip([frozen, ss_clip])
        if tts_path:
            # Metin yorumu - TTS sesi var
            audio = _sub(AudioFileClip(tts_path), 0, tts_dur)
            seg   = _audio(composite, audio)
        else:
            # GIF/Resim yorumu - ses yok, sadece video
            seg = composite
        parcalar.append(seg)
        prev_t = freeze_t
        log(f"  Segment hazır (freeze@{freeze_t:.1f}s)", "ok")

    if prev_t < video.duration - 0.1:
        parcalar.append(_sub(video, prev_t, video.duration))

    log("Parçalar birleştiriliyor...", "warn")
    final = concatenate_videoclips(parcalar, method="compose")

    # ── Çerçeveli format ─────────────────────
    if frame_ayarlari:
        log("Çerçeve uygulanıyor (1080×1920)...", "warn")
        from logic_frame import apply_frame_to_clip
        final = apply_frame_to_clip(
            final,
            kanal_adi        = frame_ayarlari.get("kanal_adi", ""),
            kanal_handle     = frame_ayarlari.get("kanal_handle", ""),
            kanal_foto_path  = frame_ayarlari.get("kanal_foto", ""),
            baslik           = frame_ayarlari.get("baslik", ""),
            bg_renk          = frame_ayarlari.get("bg_renk", "white"),
        )
        log("Çerçeve hazır ✓", "ok")

    log("Render başlıyor...", "warn")
    final.write_videofile(out_vid, codec="libx264", audio_codec="aac",
                          fps=30, threads=4, logger=None)
    video.close()
    final.close()

    log(f"TAMAMLANDI → {out_vid}", "ok")
    if on_complete:
        on_complete(out_vid)
    return out_vid


# ─────────────────────────────────────────────
#  Önizleme (~5sn)
# ─────────────────────────────────────────────
def render_preview(video_path, first_row, voice, out_path,
                   log_fn=None, frame_ayarlari=None):
    import tempfile

    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)

    tts_path = os.path.join(tempfile.gettempdir(), "preview_tts.mp3")
    make_tts(first_row["metin"] or "Örnek yorum metni", voice, tts_path)
    tts_dur = tts_duration(tts_path)

    video    = VideoFileClip(video_path)
    W, H     = video.size
    SS_W     = int(W * 0.88)
    freeze_t = min(max(0.0, float(first_row["zaman"])), video.duration - 2.0)

    part1      = _sub(video, max(0.0, freeze_t - 2.0), freeze_t)
    frozen     = _freeze(video, freeze_t, tts_dur)
    ss_img     = _load_ss_clip(first_row["path"], tts_dur)
    ss_img     = _resize(ss_img, SS_W)
    ss_clip    = _pos(ss_img, ("center", H - ss_img.size[1] - 180))
    audio      = _sub(AudioFileClip(tts_path), 0, tts_dur)
    freeze_seg = _audio(CompositeVideoClip([frozen, ss_clip]), audio)

    clips = [part1, freeze_seg]
    post_end = min(video.duration, freeze_t + 1.0)
    if post_end > freeze_t + 0.05:
        clips.append(_sub(video, freeze_t, post_end))

    preview = concatenate_videoclips(clips, method="compose")

    if frame_ayarlari:
        from logic_frame import apply_frame_to_clip
        preview = apply_frame_to_clip(
            preview,
            kanal_adi        = frame_ayarlari.get("kanal_adi", ""),
            kanal_handle     = frame_ayarlari.get("kanal_handle", ""),
            kanal_foto_path  = frame_ayarlari.get("kanal_foto", ""),
            baslik           = frame_ayarlari.get("baslik", ""),
            bg_renk          = frame_ayarlari.get("bg_renk", "white"),
        )

    preview.write_videofile(out_path, codec="libx264", audio_codec="aac",
                             fps=30, threads=2, logger=None)
    video.close()
    preview.close()
    log(f"Önizleme hazır → {out_path}", "ok")
    return out_path