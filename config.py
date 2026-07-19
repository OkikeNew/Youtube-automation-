"""
config.py — Renkler, fontlar, sabitler
"""

C = {
    "bg":      "#0a0a0f",
    "surface": "#111118",
    "card":    "#18181f",
    "border":  "#2a2a3a",
    "accent":  "#A91101",   # kırmızı — ana vurgu
    "accent2": "#30D5C8",   # turkuaz — ikincil vurgu
    "gold":    "#F59E0B",   # altın — freeze süresi
    "text":    "#F1F0FF",
    "sub":     "#6B7280",
    "ok":      "#10B981",
    "err":     "#EF4444",
    "warn":    "#F59E0B",
    "info":    "#30D5C8",
    "nav":     "#0d0d16",
}

FONT_MONO  = ("Consolas", 9)
FONT_TITLE = ("Consolas", 11, "bold")
FONT_BIG   = ("Consolas", 18, "bold")

COOKIE_FILE = "insta_session.pkl"
COOKIE_TR   = "accounts/tr_ig_session.pkl"
COOKIE_EN   = "accounts/en_ig_session.pkl"

TTS_VOICES = ["tr-TR-AhmetNeural", "tr-TR-EmelNeural"]
SCREENSHOT_TOOL = "screenshot_tool.py"