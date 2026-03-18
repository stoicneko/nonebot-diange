"""NetEase Cloud Music search plugin for NoneBot2."""
from __future__ import annotations

import time
from collections import defaultdict

from nonebot import get_driver, on_command
from nonebot.adapters.onebot.v11 import Bot, Message, MessageEvent
from nonebot.params import CommandArg

from plugins.music_search.card import build_music_segment
from plugins.music_search.config import COOLDOWN_SECONDS
from plugins.music_search.searcher import SearchAPIError, search_song

_cooldowns: dict[int, float] = defaultdict(float)

try:
    get_driver()
except ValueError:
    song_cmd = None
else:
    song_cmd = on_command("点歌", priority=10, block=True)

    @song_cmd.handle()
    async def handle_song(bot: Bot, event: MessageEvent, args: Message = CommandArg()):
        del bot
        user_id = int(event.get_user_id())
        now = time.time()
        if now - _cooldowns[user_id] < COOLDOWN_SECONDS:
            return
        _cooldowns[user_id] = now

        keyword = args.extract_plain_text().strip()
        if not keyword:
            await song_cmd.finish("请输入歌曲关键词，例如：#点歌 我爱你")

        try:
            result = await search_song(keyword)
        except SearchAPIError:
            await song_cmd.finish("搜索失败，请稍后重试")
            return

        if result is None:
            await song_cmd.finish("没有找到匹配的歌曲")

        await song_cmd.finish(build_music_segment(result))
