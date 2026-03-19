"""NetEase Cloud Music search plugin for NoneBot2."""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Literal

from nonebot import get_driver, on_startswith
from nonebot.adapters.onebot.v11 import (
    Adapter,
    Bot,
    Event,
    MessageEvent,
    PrivateMessageEvent,
)

from plugins.music_search.card import build_music_segment
from plugins.music_search.config import COOLDOWN_SECONDS
from plugins.music_search.searcher import search_song

_cooldowns: dict[int, float] = defaultdict(float)


async def _send(bot: Bot, event: Event, message) -> None:
    """Send message, routing to target_id for self-sent events."""
    if isinstance(event, SelfSentPrivateMessageEvent) and event.target_id:
        await bot.send_private_msg(user_id=event.target_id, message=message)
    else:
        await bot.send(event, message)


async def _do_search(bot: Bot, event: Event, user_id: int, keyword: str) -> None:
    """Shared search logic."""
    now = time.time()
    if now - _cooldowns[user_id] < COOLDOWN_SECONDS:
        return
    _cooldowns[user_id] = now

    keyword = keyword.strip()
    if not keyword:
        return

    result = await search_song(keyword)
    if result is None:
        await _send(bot, event, "没有找到匹配的歌曲")
        return

    await _send(bot, event, build_music_segment(result))


# Custom event models for self-sent messages (post_type: message_sent)
class SelfSentMessageEvent(MessageEvent):
    post_type: Literal["message_sent"]  # type: ignore[assignment]

    def get_type(self) -> str:
        return "message"


class SelfSentPrivateMessageEvent(SelfSentMessageEvent):
    message_type: Literal["private"]  # type: ignore[assignment]
    target_id: int = 0



Adapter.add_custom_model(SelfSentPrivateMessageEvent)

try:
    get_driver()
except ValueError:
    song_cmd = None
else:
    song_cmd = on_startswith("#", priority=10, block=True)

    @song_cmd.handle()
    async def handle_song(bot: Bot, event: MessageEvent):
        if not isinstance(event, (PrivateMessageEvent, SelfSentPrivateMessageEvent)):
            return
        user_id = int(event.get_user_id())
        keyword = event.get_plaintext().lstrip("#").strip()
        await _do_search(bot, event, user_id, keyword)
