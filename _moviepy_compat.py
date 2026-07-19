"""
_moviepy_compat.py — moviepy v2+ import noktası
moviepy 2.x: from moviepy import VideoFileClip (editor klasörü YOK)
"""

from moviepy import (
    VideoFileClip,
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
)