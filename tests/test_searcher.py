import httpx
import pytest
import respx

from plugins.music_search import config
from plugins.music_search.searcher import (
    SearchAPIError,
    best_match,
    parse_songs,
    search_song,
)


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
                    {
                        "id": 2,
                        "name": "OK",
                        "artists": [{"name": "B"}],
                        "album": {"picUrl": ""},
                    },
                ],
            },
            "code": 200,
        }
        songs = parse_songs(raw)
        assert len(songs) == 1
        assert songs[0]["id"] == 2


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


class TestSearchSong:
    @respx.mock
    async def test_returns_best_match(self):
        route = respx.post(config.NETEASE_SEARCH_URL).mock(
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
        assert route.called
        assert result is not None
        assert result["id"] == 99
        assert result["name"] == "我爱你"
        assert result["artist"] == "歌手"

    @respx.mock
    async def test_raises_on_api_error(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(return_value=httpx.Response(500))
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
