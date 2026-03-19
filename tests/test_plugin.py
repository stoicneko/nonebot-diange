import importlib
import time
from unittest.mock import AsyncMock

import nonebot
import pytest


def load_runtime_plugin():
    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init()

    module = importlib.import_module("plugins.music_search")
    return importlib.reload(module)


class SendCapture:
    """Captures messages sent via _send."""

    def __init__(self):
        self.messages = []

    async def __call__(self, bot, event, message):
        self.messages.append(message)


@pytest.mark.asyncio
async def test_do_search_ignores_requests_in_cooldown(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    plugin._cooldowns[10001] = time.time()
    monkeypatch.setattr(plugin, "search_song", AsyncMock(side_effect=AssertionError))

    capture = SendCapture()
    monkeypatch.setattr(plugin, "_send", capture)

    await plugin._do_search(object(), object(), 10001, "我爱你")
    assert capture.messages == []


@pytest.mark.asyncio
async def test_do_search_ignores_empty_keyword(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    monkeypatch.setattr(plugin, "search_song", AsyncMock(side_effect=AssertionError))

    capture = SendCapture()
    monkeypatch.setattr(plugin, "_send", capture)

    await plugin._do_search(object(), object(), 10001, "  ")
    assert capture.messages == []


@pytest.mark.asyncio
async def test_do_search_returns_no_match_message(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    monkeypatch.setattr(plugin, "search_song", AsyncMock(return_value=None))

    capture = SendCapture()
    monkeypatch.setattr(plugin, "_send", capture)

    await plugin._do_search(object(), object(), 10001, "不存在")
    assert capture.messages == ["没有找到匹配的歌曲"]


@pytest.mark.asyncio
async def test_do_search_sends_music_segment(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    song = {"id": 99, "name": "我爱你", "artist": "歌手", "pic_url": "https://pic"}
    monkeypatch.setattr(plugin, "search_song", AsyncMock(return_value=song))
    monkeypatch.setattr(plugin, "build_music_segment", lambda s: {"segment": s["id"]})

    capture = SendCapture()
    monkeypatch.setattr(plugin, "_send", capture)

    await plugin._do_search(object(), object(), 10001, "我爱你")
    assert capture.messages == [{"segment": 99}]


@pytest.mark.asyncio
async def test_do_search_cooldown_expires(monkeypatch):
    plugin = load_runtime_plugin()
    plugin._cooldowns.clear()
    plugin._cooldowns[10001] = time.time() - 10  # expired
    monkeypatch.setattr(plugin, "search_song", AsyncMock(return_value=None))

    capture = SendCapture()
    monkeypatch.setattr(plugin, "_send", capture)

    await plugin._do_search(object(), object(), 10001, "我爱你")
    assert capture.messages == ["没有找到匹配的歌曲"]
