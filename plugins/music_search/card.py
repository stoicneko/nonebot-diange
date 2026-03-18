from __future__ import annotations

from typing import Any

from nonebot.adapters.onebot.v11 import MessageSegment

from plugins.music_search.config import NETEASE_AUDIO_URL, NETEASE_SONG_URL


def build_music_segment(song: dict[str, Any]) -> MessageSegment:
    """Build a custom music card segment from normalized song data."""
    song_id = song["id"]
    return MessageSegment(
        type="music",
        data={
            "type": "custom",
            "url": NETEASE_SONG_URL.format(song_id=song_id),
            "audio": NETEASE_AUDIO_URL.format(song_id=song_id),
            "title": song["name"],
            "content": song["artist"],
            "image": song["pic_url"],
        },
    )
