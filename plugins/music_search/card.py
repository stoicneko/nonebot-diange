from __future__ import annotations

from typing import Any

from nonebot.adapters.onebot.v11 import MessageSegment

from plugins.music_search.config import (
    NETEASE_AUDIO_URL,
    NETEASE_SONG_URL,
    QQ_SONG_URL,
    QQ_AUDIO_URL,
)


def build_music_segment(song: dict[str, Any]) -> MessageSegment:
    """Build a custom music card segment. Supports NetEase (163) and QQ Music (qq)."""
    source = song.get("source", "163")
    song_id = song["id"]

    if source == "qq":
        songmid = song.get("songmid", "")
        return MessageSegment(
            type="music",
            data={
                "type": "custom",
                "url": QQ_SONG_URL.format(songmid=songmid),
                "audio": QQ_AUDIO_URL.format(songmid=songmid),
                "title": song["name"],
                "content": song.get("artist", ""),
                "image": song.get("pic_url", ""),
            },
        )

    # NetEase (default)
    return MessageSegment(
        type="music",
        data={
            "type": "custom",
            "url": NETEASE_SONG_URL.format(song_id=song_id),
            "audio": NETEASE_AUDIO_URL.format(song_id=song_id),
            "title": song["name"],
            "content": song.get("artist", ""),
            "image": song.get("pic_url", ""),
        },
    )
