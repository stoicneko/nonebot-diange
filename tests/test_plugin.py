import importlib
import time
from unittest.mock import AsyncMock

import nonebot
import pytest
from nonebot.adapters.onebot.v11 import Message

from plugins.music_search.searcher import SearchAPIError


class FinishCalled(Exception):
    """Sentinel exception for intercepted matcher.finish calls."""


class DummyEvent:
    def __init__(self, user_id: str = "10001"):
        self._user_id = user_id

    def get_user_id(self) -> str:
        return self._user_id


def load_runtime_plugin():
    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init()

    module = importlib.import_module("plugins.music_search")
    return importlib.reload(module)


@pytest.mark.asyncio
async def test_handle_song_ignores_requests_in_cooldown(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    plugin._cooldowns[10001] = time.time()
    monkeypatch.setattr(plugin, "search_song", AsyncMock(side_effect=AssertionError))

    async def unexpected_finish(message):
        raise AssertionError(message)

    monkeypatch.setattr(plugin.song_cmd, "finish", unexpected_finish)

    result = await plugin.handle_song(object(), DummyEvent(), Message("我爱你"))
    assert result is None


@pytest.mark.asyncio
async def test_handle_song_requires_keyword(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    received = {}

    async def fake_finish(message):
        received["message"] = message
        raise FinishCalled

    monkeypatch.setattr(plugin.song_cmd, "finish", fake_finish)

    with pytest.raises(FinishCalled):
        await plugin.handle_song(object(), DummyEvent(), Message(" "))

    assert received["message"] == "请输入歌曲关键词，例如：#点歌 我爱你"


@pytest.mark.asyncio
async def test_handle_song_returns_error_message_on_search_failure(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    received = {}
    monkeypatch.setattr(
        plugin,
        "search_song",
        AsyncMock(side_effect=SearchAPIError("boom")),
    )

    async def fake_finish(message):
        received["message"] = message
        raise FinishCalled

    monkeypatch.setattr(plugin.song_cmd, "finish", fake_finish)

    with pytest.raises(FinishCalled):
        await plugin.handle_song(object(), DummyEvent(), Message("我爱你"))

    assert received["message"] == "搜索失败，请稍后重试"


@pytest.mark.asyncio
async def test_handle_song_returns_no_match_message(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    received = {}
    monkeypatch.setattr(plugin, "search_song", AsyncMock(return_value=None))

    async def fake_finish(message):
        received["message"] = message
        raise FinishCalled

    monkeypatch.setattr(plugin.song_cmd, "finish", fake_finish)

    with pytest.raises(FinishCalled):
        await plugin.handle_song(object(), DummyEvent(), Message("不存在"))

    assert received["message"] == "没有找到匹配的歌曲"


@pytest.mark.asyncio
async def test_handle_song_finishes_with_music_segment(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    received = {}
    song = {"id": 99, "name": "我爱你", "artist": "歌手", "pic_url": "https://pic"}
    monkeypatch.setattr(plugin, "search_song", AsyncMock(return_value=song))
    monkeypatch.setattr(plugin, "build_music_segment", lambda item: {"segment": item["id"]})

    async def fake_finish(message):
        received["message"] = message
        raise FinishCalled

    monkeypatch.setattr(plugin.song_cmd, "finish", fake_finish)

    with pytest.raises(FinishCalled):
        await plugin.handle_song(object(), DummyEvent(), Message("我爱你"))

    assert received["message"] == {"segment": 99}
