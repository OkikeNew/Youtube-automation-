"""
logic_youtube.py — YouTube yükleme (Shorts desteği dahil)

Shorts kuralı:
  - Dikey video (9:16) → otomatik Shorts olarak işaretlenir
  - Başlık veya açıklamaya #Shorts eklenir
  - categoryId 22 = People & Blogs (Shorts için uygun)
"""

import os
import pickle

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
from account_manager import yt_token_path as _yt_path, yt_secrets_path as _yt_secrets


# ─────────────────────────────────────────────
#  Auth
# ─────────────────────────────────────────────
def get_youtube_service(log_fn=None):
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None

    if os.path.exists(_yt_path()):
        with open(_yt_path(), "rb") as f:
            creds = pickle.load(f)

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            log("Token yenilendi ✓", "ok")
        except:
            creds = None
            log("Token süresi dolmuş, yeniden giriş gerekiyor.", "warn")

    if not creds or not creds.valid:
        if not os.path.exists(_yt_secrets()):
            raise FileNotFoundError(
                f"'{_yt_secrets()}' bulunamadı! studio klasörüne koy.")
        log("Tarayıcı açılıyor — Google hesabına izin ver...", "warn")
        flow  = InstalledAppFlow.from_client_secrets_file(_yt_secrets(), SCOPES)
        creds = flow.run_local_server(port=0)
        log("Giriş başarılı ✓", "ok")

    with open(_yt_path(), "wb") as f:
        pickle.dump(creds, f)

    return build("youtube", "v3", credentials=creds)


def logout_youtube():
    if os.path.exists(_yt_path()):
        os.remove(_yt_path())


def token_exists():
    return os.path.exists(_yt_path())


def fetch_channel_info(log_fn=None):
    import urllib.request
    from account_manager import get_active, ACCOUNTS_DIR
    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)
    svc   = get_youtube_service(log_fn=log_fn)
    resp  = svc.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    if not items: raise RuntimeError("YouTube kanalı bulunamadı.")
    snippet  = items[0]["snippet"]
    adi      = snippet.get("title", "")
    handle   = snippet.get("customUrl", "")
    if handle and not handle.startswith("@"): handle = "@" + handle
    thumbs   = snippet.get("thumbnails", {})
    foto_url = (thumbs.get("high") or thumbs.get("medium") or
                thumbs.get("default") or {}).get("url", "")
    foto_path = ""
    if foto_url:
        key = get_active()
        foto_path = os.path.join(ACCOUNTS_DIR, f"{key}_channel_foto.jpg")
        try:
            urllib.request.urlretrieve(foto_url, foto_path)
            log("Profil fotoğrafı indirildi ✓", "ok")
        except Exception as e:
            log(f"Fotoğraf indirilemedi: {e}", "warn")
            foto_path = ""
    log(f"Kanal: {adi}  {handle}", "ok")
    return {"kanal_adi": adi, "kanal_handle": handle,
            "foto_url": foto_url, "foto_path": foto_path}


# ─────────────────────────────────────────────
#  Video boyutunu kontrol et (Shorts mı?)
# ─────────────────────────────────────────────
def is_vertical_video(video_path):
    """Video dikey mi? (9:16 → Shorts)"""
    try:
        from _moviepy_compat import VideoFileClip
        clip = VideoFileClip(video_path)
        w, h = clip.size
        clip.close()
        return h > w   # yükseklik > genişlik = dikey
    except:
        return False


def is_shorts_duration(video_path):
    """Video 3 dakikadan kısa mı? (Shorts limiti)"""
    try:
        from _moviepy_compat import VideoFileClip
        clip = VideoFileClip(video_path)
        dur  = clip.duration
        clip.close()
        return dur <= 180
    except:
        return True


# ─────────────────────────────────────────────
#  Yükle
# ─────────────────────────────────────────────
def upload_video(
    video_path,
    title,
    description="",
    privacy="private",
    category_id="22",
    force_shorts=False,
    publish_at=None,
    log_fn=None,
    progress_fn=None,
):
    from googleapiclient.http import MediaFileUpload

    def log(msg, tag=""):
        if log_fn: log_fn(msg, tag)

    # Shorts kontrolü
    vertical = is_vertical_video(video_path)
    short_dur = is_shorts_duration(video_path)
    is_shorts = force_shorts or (vertical and short_dur)

    if is_shorts:
        log("Shorts formatı algılandı (dikey + ≤3dk) ✓", "ok")
        # #Shorts tag'i başlık veya açıklamada yoksa ekle
        if "#shorts" not in title.lower() and "#shorts" not in description.lower():
            description = "#Shorts\n\n" + description if description else "#Shorts"
    else:
        log("Normal video (yatay veya >3dk)", "info")

    youtube = get_youtube_service(log_fn)

    body = {
        "snippet": {
            "title":       title,
            "description": description,
            "categoryId":  category_id,
            "tags":        ["#Shorts", "shorts"] if is_shorts else [],
        },
        "status": {
            "privacyStatus":    privacy,
            "madeForKids":      False,
            "selfDeclaredMadeForKids": False,
        },
    }

    if publish_at:
        body["status"]["publishAt"] = publish_at
        body["status"]["privacyStatus"] = "private"

    log(f"Yükleniyor: {os.path.basename(video_path)}", "info")
    log(f"Başlık: {title}", "dim")
    log(f"Format: {'📱 Shorts' if is_shorts else '🖥 Normal Video'}", "dim")
    log(f"Gizlilik: {privacy}", "dim")

    media   = MediaFileUpload(video_path, chunksize=1024 * 1024, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status and progress_fn:
            progress_fn(int(status.progress() * 100))

    video_id = response["id"]
    url = f"https://www.youtube.com/shorts/{video_id}" if is_shorts \
          else f"https://www.youtube.com/watch?v={video_id}"

    log(f"Yükleme tamamlandı ✓", "ok")
    log(f"Link: {url}", "ok")
    return video_id, url, is_shorts