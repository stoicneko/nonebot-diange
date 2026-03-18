# 网易云点歌 QQ 机器人 Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a NoneBot2 plugin that responds to `#点歌 <keyword>` in QQ chats by searching NetEase Cloud Music and sending a rich music card.

**Architecture:** NoneBot2 bot with a single plugin (`music_search`). The plugin listens for `#点歌` commands, searches NetEase Cloud Music via HTTP API, fuzzy-matches song names with `difflib`, and replies with a custom OneBot music card. Protocol backend (NapCat) is external — not part of this codebase. Core logic (`searcher.py`, `card.py`) is kept free of NoneBot2 imports so it can be tested independently.

**Tech Stack:** Python 3.10+, NoneBot2, nonebot-adapter-onebot, httpx, difflib, pytest, pytest-asyncio, respx

**Spec:** `docs/superpowers/specs/2026-03-18-wyy-music-bot-design.md`

---

### File Map

```
wyy/
├── bot.py                          # NoneBot2 entry point
├── .env.example                    # Env config template
├── .gitignore
├── pyproject.toml                  # Project deps + build config
├── tests/
│   ├── __init__.py
│   ├── conftest.py                 # Path setup for plugin imports
│   ├── test_searcher.py            # Tests for searcher module
│   └── test_card.py                # Tests for card builder
└── plugins/
    └── music_search/
        ├── __init__.py             # Command handler + cooldown (NoneBot2-dependent)
        ├── config.py               # Constants
        ├── searcher.py             # NetEase API + fuzzy match (no NoneBot2 deps)
        └── card.py                 # Music card builder (no NoneBot2 deps)
```

Key decision: `build_music_segment` lives in `card.py` (not `__init__.py`) so it can be imported and tested without triggering NoneBot2 initialization.

---

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `bot.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=67.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "wyy-music-bot"
version = "0.1.0"
description = "QQ bot plugin: search NetEase Cloud Music by keyword and send music cards"
requires-python = ">=3.10"
dependencies = [
    "nonebot2[fastapi,websockets]>=2.2.0",
    "nonebot-adapter-onebot>=2.4.0",
    "httpx>=0.24",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "respx>=0.21",
    "pytest-cov>=5.0",
]

[tool.setuptools.packages.find]
include = ["plugins*"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Create `.gitignore`**

```
__pycache__/
*.pyc
.env
.venv/
*.egg-info/
dist/
.pytest_cache/
htmlcov/
.coverage
```

- [ ] **Step 3: Create `.env.example`**

```env
DRIVER=~fastapi+~websockets
HOST=127.0.0.1
PORT=8080
COMMAND_START=["#"]
ONEBOT_WS_URLS=["ws://127.0.0.1:3001/onebot/v11/ws"]
```

- [ ] **Step 4: Create `bot.py`**

```python
import nonebot
from nonebot.adapters.onebot.v11 import Adapter

nonebot.init()

driver = nonebot.get_driver()
driver.register_adapter(Adapter)

nonebot.load_plugins("plugins")

if __name__ == "__main__":
    nonebot.run()
```

- [ ] **Step 5: Create `tests/conftest.py` and `tests/__init__.py`**

Create `tests/__init__.py` (empty file).

Create `tests/conftest.py`:

```python
import sys
from pathlib import Path

# Ensure project root is on sys.path so `plugins.*` imports work in tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
```

- [ ] **Step 6: Set up venv and install dependencies**

Run: `cd /home/zhaole_lv/Documents/wyy && python3 -m venv .venv && source .venv/bin/activate.fish && pip install -e ".[dev]"`

(If using bash instead of fish: `source .venv/bin/activate`)

Expected: All packages install successfully.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .gitignore .env.example bot.py tests/
git commit -m "chore: scaffold NoneBot2 project with dependencies and test config"
```

---

### Task 2: Plugin config

**Files:**
- Create: `plugins/music_search/__init__.py` (placeholder)
- Create: `plugins/music_search/config.py`

- [ ] **Step 1: Create plugin directory with placeholder `__init__.py`**

Create `plugins/music_search/__init__.py`:

```python
"""NetEase Cloud Music search plugin for NoneBot2."""
```

- [ ] **Step 2: Create `plugins/music_search/config.py`**

```python
NETEASE_SEARCH_URL = "https://music.163.com/api/search/get"
NETEASE_SONG_URL = "https://music.163.com/song?id={song_id}"
NETEASE_AUDIO_URL = "https://music.163.com/song/media/outer/url?id={song_id}.mp3"
SEARCH_LIMIT = 20
MATCH_THRESHOLD = 0.4
COOLDOWN_SECONDS = 5
REQUEST_TIMEOUT = 10
```

- [ ] **Step 3: Commit**

```bash
git add plugins/
git commit -m "chore: add music_search plugin skeleton and config"
```

---

### Task 3: Searcher — API response parsing (TDD)

**Files:**
- Create: `plugins/music_search/searcher.py`
- Create: `tests/test_searcher.py`

- [ ] **Step 1: Write failing test for `parse_songs`**

Create `tests/test_searcher.py`:

```python
from plugins.music_search.searcher import parse_songs


class TestParseSongs:
    def test_extracts_song_fields(self):
        raw = {
            "result": {
                "songs": [
                    {
                        "id": 123,
                        "name": "我爱你",
                        "artists": [{"name": "陈百强"}],
                        "album": {
                            "name": "一生何求",
                            "picUrl": "https://example.com/pic.jpg",
                        },
                    }
                ],
                "songCount": 1,
            },
            "code": 200,
        }
        songs = parse_songs(raw)
        assert len(songs) == 1
        assert songs[0]["id"] == 123
        assert songs[0]["name"] == "我爱你"
        assert songs[0]["artist"] == "陈百强"
        assert songs[0]["pic_url"] == "https://example.com/pic.jpg"

    def test_returns_empty_on_no_songs(self):
        assert parse_songs({"result": {"songs": []}, "code": 200}) == []

    def test_returns_empty_on_missing_result_key(self):
        assert parse_songs({"code": 200}) == []

    def test_joins_multiple_artists(self):
        raw = {
            "result": {
                "songs": [
                    {
                        "id": 1,
                        "name": "Song",
                        "artists": [{"name": "A"}, {"name": "B"}],
                        "album": {"name": "Album", "picUrl": "https://x.com/p.jpg"},
                    }
                ],
            },
            "code": 200,
        }
        songs = parse_songs(raw)
        assert songs[0]["artist"] == "A / B"

    def test_skips_song_missing_required_fields(self):
        raw = {
            "result": {
                "songs": [
                    {"artists": [{"name": "A"}], "album": {"picUrl": ""}},
                    {"id": 2, "name": "OK", "artists": [{"name": "B"}], "album": {"picUrl": ""}},
                ],
            },
            "code": 200,
        }
        songs = parse_songs(raw)
        assert len(songs) == 1
        assert songs[0]["id"] == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/zhaole_lv/Documents/wyy && source .venv/bin/activate.fish && python -m pytest tests/test_searcher.py::TestParseSongs -v`
Expected: FAIL — `ImportError: cannot import name 'parse_songs'`

- [ ] **Step 3: Implement `parse_songs` in `searcher.py`**

Create `plugins/music_search/searcher.py`:

```python
from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

import httpx

from plugins.music_search.config import (
    MATCH_THRESHOLD,
    NETEASE_SEARCH_URL,
    REQUEST_TIMEOUT,
    SEARCH_LIMIT,
)


class SearchAPIError(Exception):
    """Raised when the NetEase search API call fails."""


def parse_songs(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract song info from NetEase API response."""
    songs_raw = data.get("result", {}).get("songs") or []
    result: list[dict[str, Any]] = []
    for song in songs_raw:
        if "id" not in song or "name" not in song:
            continue
        artist_names = [a.get("name", "") for a in song.get("artists", [])]
        result.append(
            {
                "id": song["id"],
                "name": song["name"],
                "artist": " / ".join(artist_names),
                "pic_url": song.get("album", {}).get("picUrl", ""),
            }
        )
    return result
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_searcher.py::TestParseSongs -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add plugins/music_search/searcher.py tests/test_searcher.py
git commit -m "feat: add parse_songs to extract song data from API response"
```

---

### Task 4: Searcher — fuzzy matching (TDD)

**Files:**
- Modify: `plugins/music_search/searcher.py`
- Modify: `tests/test_searcher.py`

- [ ] **Step 1: Write failing test for `best_match`**

Append to `tests/test_searcher.py`:

```python
from plugins.music_search.searcher import best_match


class TestBestMatch:
    def test_exact_match(self):
        songs = [
            {"id": 1, "name": "我爱你", "artist": "A", "pic_url": ""},
            {"id": 2, "name": "你爱我", "artist": "B", "pic_url": ""},
        ]
        result = best_match("我爱你", songs)
        assert result is not None
        assert result["id"] == 1

    def test_partial_match(self):
        songs = [
            {"id": 1, "name": "我爱你中国", "artist": "A", "pic_url": ""},
            {"id": 2, "name": "完全不同", "artist": "B", "pic_url": ""},
        ]
        result = best_match("我爱你", songs)
        assert result is not None
        assert result["id"] == 1

    def test_no_match_below_threshold(self):
        songs = [
            {"id": 1, "name": "ABCDEFGHIJ", "artist": "A", "pic_url": ""},
        ]
        result = best_match("我爱你", songs, threshold=0.4)
        assert result is None

    def test_empty_songs_returns_none(self):
        assert best_match("keyword", []) is None

    def test_custom_threshold(self):
        songs = [
            {"id": 1, "name": "我爱你很多很多", "artist": "A", "pic_url": ""},
        ]
        result = best_match("我爱你", songs, threshold=0.99)
        assert result is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_searcher.py::TestBestMatch -v`
Expected: FAIL — `ImportError: cannot import name 'best_match'`

- [ ] **Step 3: Implement `best_match`**

Add to `plugins/music_search/searcher.py` (after `parse_songs`):

```python
def best_match(
    keyword: str,
    songs: list[dict[str, Any]],
    threshold: float = MATCH_THRESHOLD,
) -> dict[str, Any] | None:
    """Find the song whose name is most similar to the keyword."""
    if not songs:
        return None
    scored = [
        (song, SequenceMatcher(None, keyword, song["name"]).ratio())
        for song in songs
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    best_song, best_score = scored[0]
    if best_score < threshold:
        return None
    return best_song
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_searcher.py::TestBestMatch -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add plugins/music_search/searcher.py tests/test_searcher.py
git commit -m "feat: add best_match fuzzy matching for song names"
```

---

### Task 5: Searcher — async search function (TDD)

**Files:**
- Modify: `plugins/music_search/searcher.py`
- Modify: `tests/test_searcher.py`

- [ ] **Step 1: Write failing test for `search_song`**

Append to `tests/test_searcher.py`:

```python
import httpx
import respx

from plugins.music_search.searcher import search_song, SearchAPIError
from plugins.music_search import config


class TestSearchSong:
    @respx.mock
    async def test_returns_best_match(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "result": {
                        "songs": [
                            {
                                "id": 99,
                                "name": "我爱你",
                                "artists": [{"name": "歌手"}],
                                "album": {"name": "专辑", "picUrl": "https://pic.com/a.jpg"},
                            }
                        ],
                        "songCount": 1,
                    },
                    "code": 200,
                },
            )
        )
        result = await search_song("我爱你")
        assert result is not None
        assert result["id"] == 99
        assert result["name"] == "我爱你"
        assert result["artist"] == "歌手"

    @respx.mock
    async def test_raises_on_api_error(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(500)
        )
        with pytest.raises(SearchAPIError):
            await search_song("我爱你")

    @respx.mock
    async def test_raises_on_timeout(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            side_effect=httpx.TimeoutException("timeout")
        )
        with pytest.raises(SearchAPIError):
            await search_song("我爱你")

    @respx.mock
    async def test_raises_on_connect_error(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            side_effect=httpx.ConnectError("connection refused")
        )
        with pytest.raises(SearchAPIError):
            await search_song("我爱你")

    @respx.mock
    async def test_returns_none_when_no_match(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={"result": {"songs": []}, "code": 200},
            )
        )
        result = await search_song("不存在的歌")
        assert result is None
```

Note: add `import pytest` at the top of the file if not already present.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_searcher.py::TestSearchSong -v`
Expected: FAIL — `ImportError: cannot import name 'search_song'`

- [ ] **Step 3: Implement `search_song`**

Add to `plugins/music_search/searcher.py` (after `best_match`):

```python
async def search_song(keyword: str) -> dict[str, Any] | None:
    """Search NetEase Cloud Music and return the best matching song.

    Returns the best match dict, or None if no match above threshold.
    Raises SearchAPIError on network/HTTP failures.
    """
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                NETEASE_SEARCH_URL,
                data={"s": keyword, "type": 1, "limit": SEARCH_LIMIT, "offset": 0},
                headers={"Referer": "https://music.163.com"},
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise SearchAPIError(str(exc)) from exc

    songs = parse_songs(response.json())
    return best_match(keyword, songs)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_searcher.py::TestSearchSong -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add plugins/music_search/searcher.py tests/test_searcher.py
git commit -m "feat: add search_song with SearchAPIError for API failures"
```

---

### Task 6: Card builder (TDD)

**Files:**
- Create: `plugins/music_search/card.py`
- Create: `tests/test_card.py`

- [ ] **Step 1: Write failing test for `build_music_segment`**

Create `tests/test_card.py`:

```python
from plugins.music_search.card import build_music_segment


class TestBuildMusicSegment:
    def test_builds_correct_segment(self):
        song = {
            "id": 99,
            "name": "我爱你",
            "artist": "歌手A",
            "pic_url": "https://pic.com/a.jpg",
        }
        seg = build_music_segment(song)
        assert seg.type == "music"
        assert seg.data["type"] == "custom"
        assert seg.data["title"] == "我爱你"
        assert seg.data["content"] == "歌手A"
        assert seg.data["url"] == "https://music.163.com/song?id=99"
        assert seg.data["audio"] == "https://music.163.com/song/media/outer/url?id=99.mp3"
        assert seg.data["image"] == "https://pic.com/a.jpg"

    def test_handles_empty_pic_url(self):
        song = {"id": 1, "name": "Test", "artist": "X", "pic_url": ""}
        seg = build_music_segment(song)
        assert seg.data["image"] == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_card.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'plugins.music_search.card'`

- [ ] **Step 3: Implement `card.py`**

Create `plugins/music_search/card.py`:

```python
from __future__ import annotations

from typing import Any

from nonebot.adapters.onebot.v11 import MessageSegment

from plugins.music_search.config import NETEASE_AUDIO_URL, NETEASE_SONG_URL


def build_music_segment(song: dict[str, Any]) -> MessageSegment:
    """Build a custom music card MessageSegment from song data."""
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_card.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add plugins/music_search/card.py tests/test_card.py
git commit -m "feat: add card builder module for music message segments"
```

---

### Task 7: Plugin command handler

**Files:**
- Modify: `plugins/music_search/__init__.py`

- [ ] **Step 1: Implement the command handler**

Write `plugins/music_search/__init__.py`:

```python
"""NetEase Cloud Music search plugin for NoneBot2."""
from __future__ import annotations

import time
from collections import defaultdict

from nonebot import on_command
from nonebot.adapters.onebot.v11 import Bot, Message, MessageEvent
from nonebot.params import CommandArg

from plugins.music_search.card import build_music_segment
from plugins.music_search.config import COOLDOWN_SECONDS
from plugins.music_search.searcher import SearchAPIError, search_song

# Per-user cooldown tracker: user_id -> last_trigger_time
# (mutable dict for transient runtime state — intentional)
_cooldowns: dict[int, float] = defaultdict(float)

song_cmd = on_command("点歌", priority=10, block=True)


@song_cmd.handle()
async def handle_song(bot: Bot, event: MessageEvent, args: Message = CommandArg()):
    user_id = int(event.get_user_id())

    # Cooldown check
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
```

- [ ] **Step 2: Commit**

```bash
git add plugins/music_search/__init__.py
git commit -m "feat: add command handler with cooldown and error differentiation"
```

---

### Task 8: Run full test suite and verify coverage

**Files:** (no new files)

- [ ] **Step 1: Run all tests**

Run: `python -m pytest tests/ -v`
Expected: All tests pass (17 total: 5 parse_songs + 5 best_match + 5 search_song + 2 card)

- [ ] **Step 2: Check coverage**

Run: `python -m pytest tests/ --cov=plugins --cov-report=term-missing`
Expected: ≥ 80% coverage on `plugins/music_search/`. The `__init__.py` handler is not directly unit-tested (requires NoneBot2 runtime), but `searcher.py`, `card.py`, and `config.py` should be fully covered. Since `__init__.py` is thin (delegates to tested modules), overall coverage should meet the threshold.

- [ ] **Step 3: If coverage < 80%, add tests for uncovered branches**

Check the `Missing` column and add tests as needed.

- [ ] **Step 4: Commit any new tests**

```bash
git add tests/
git commit -m "test: ensure 80%+ coverage on music_search plugin"
```

---

### Task 9: Smoke test

**Files:** (no new files — manual verification)

- [ ] **Step 1: Create `.env` from template**

```bash
cp .env.example .env
```

- [ ] **Step 2: Verify bot entry point loads without error**

Run: `python -c "import bot"`
Expected: No errors (NoneBot2 initializes, loads plugin, then exits).

- [ ] **Step 3: Verify `.env` is gitignored**

Run: `git status` — `.env` should NOT appear in untracked files.

- [ ] **Step 4: Final commit if anything remains**

```bash
git status
# If clean, nothing to do. Otherwise commit remaining changes.
```
