"""
account_manager.py — Aktif Instagram ve YouTube hesabını yönetir.

Hesap tipleri:
    "tr"  → Türk IG + Türk YT
    "en"  → İngiliz IG + İngiliz YT

Oturum dosyaları accounts/ klasöründe tutulur:
    accounts/tr_ig_session.pkl
    accounts/en_ig_session.pkl
    accounts/tr_yt_token.pkl
    accounts/en_yt_token.pkl
"""

import os

# ── Klasör ────────────────────────────────────────────────────────────────
ACCOUNTS_DIR = "accounts"
os.makedirs(ACCOUNTS_DIR, exist_ok=True)

# ── Hesap tanımları ───────────────────────────────────────────────────────
ACCOUNTS = {
    "tr": {
        "label":          "🇹🇷  Türkçe",
        "color":          "#E30A17",   # Türk bayrağı kırmızısı
        "ig_session":     os.path.join(ACCOUNTS_DIR, "tr_ig_session.pkl"),
        "yt_token":       os.path.join(ACCOUNTS_DIR, "tr_yt_token.pkl"),
        "yt_secrets":     "tr_client_secrets.json",   # Google Cloud'dan indir
        "tts_voices":     ["tr-TR-AhmetNeural", "tr-TR-EmelNeural"],
        "lang":           "tr",
    },
    "en": {
        "label":          "🇬🇧  İngilizce",
        "color":          "#00247D",   # İngiliz bayrağı mavisi
        "ig_session":     os.path.join(ACCOUNTS_DIR, "en_ig_session.pkl"),
        "yt_token":       os.path.join(ACCOUNTS_DIR, "en_yt_token.pkl"),
        "yt_secrets":     "en_client_secrets.json",   # Google Cloud'dan indir
        "tts_voices":     ["en-GB-RyanNeural", "en-GB-SoniaNeural"],
        "lang":           "en",
    },
}

# ── Aktif hesap (uygulama başlangıcı: tr) ────────────────────────────────
_active = "tr"
_listeners = []   # hesap değişince çağrılacak callback listesi


def get_active() -> str:
    return _active


def get_active_info() -> dict:
    return ACCOUNTS[_active]


def set_active(key: str):
    global _active
    if key not in ACCOUNTS:
        raise ValueError(f"Bilinmeyen hesap: {key}")
    _active = key
    for cb in _listeners:
        try:
            cb(key)
        except Exception:
            pass


def add_listener(cb):
    """Hesap değişince çağrılacak fonksiyon ekle."""
    if cb not in _listeners:
        _listeners.append(cb)


def remove_listener(cb):
    if cb in _listeners:
        _listeners.remove(cb)


# ── Kısayollar ────────────────────────────────────────────────────────────
def ig_session_path() -> str:
    return ACCOUNTS[_active]["ig_session"]


def yt_secrets_path() -> str:
    return ACCOUNTS[_active]["yt_secrets"]


def yt_token_path() -> str:
    return ACCOUNTS[_active]["yt_token"]


def tts_voices() -> list:
    return ACCOUNTS[_active]["tts_voices"]


def active_lang() -> str:
    return ACCOUNTS[_active]["lang"]