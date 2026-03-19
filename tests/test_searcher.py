import httpx
import pytest
import respx

from plugins.music_search import config
from plugins.music_search.searcher import (
    SearchAPIError,
    best_match,
    parse_songs,
    parse_songs_qq,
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

    def test_pic_url_fallback_to_pic_id(self):
        raw = {
            "result": {
                "songs": [
                    {
                        "id": 1,
                        "name": "Song",
                        "artists": [{"name": "A"}],
                        "album": {"picUrl": "", "picId": "abc123"},
                    }
                ],
            },
            "code": 200,
        }
        songs = parse_songs(raw)
        assert songs[0]["pic_url"] == "https://p1.music.126.net/abc123/abc123.jpg"


class TestParseSongsQQ:
    def test_extracts_song_fields(self):
        raw = {
            "data": {
                "song": {
                    "list": [
                        {
                            "songid": 100,
                            "songname": "我爱你",
                            "songmid": "mid001",
                            "singer": [{"name": "歌手"}],
                        }
                    ]
                }
            }
        }
        songs = parse_songs_qq(raw)
        assert len(songs) == 1
        assert songs[0]["id"] == 100
        assert songs[0]["name"] == "我爱你"
        assert songs[0]["songmid"] == "mid001"
        assert songs[0]["artist"] == "歌手"
        assert songs[0]["source"] == "qq"

    def test_returns_empty_on_no_songs(self):
        assert parse_songs_qq({"data": {"song": {"list": []}}}) == []

    def test_returns_empty_on_missing_keys(self):
        assert parse_songs_qq({}) == []

    def test_skips_song_missing_required_fields(self):
        raw = {
            "data": {
                "song": {
                    "list": [
                        {"singer": [{"name": "A"}]},
                        {"songid": 2, "songname": "OK", "songmid": "m2", "singer": [{"name": "B"}]},
                    ]
                }
            }
        }
        songs = parse_songs_qq(raw)
        assert len(songs) == 1
        assert songs[0]["id"] == 2


class TestBestMatch:
    def test_exact_match(self):
        songs = [
            {"id": 1, "name": "我爱你", "artist": "A", "pic_url": ""},
            {"id": 2, "name": "你爱我", "artist": "B", "pic_url": ""},
        ]
        matched, closest, score = best_match("我爱你", songs)
        assert matched is not None
        assert matched["id"] == 1
        assert score == 1.0

    def test_partial_match(self):
        songs = [
            {"id": 1, "name": "我爱你中国", "artist": "A", "pic_url": ""},
            {"id": 2, "name": "完全不同", "artist": "B", "pic_url": ""},
        ]
        matched, closest, score = best_match("我爱你", songs)
        assert matched is not None
        assert matched["id"] == 1

    def test_no_match_below_threshold(self):
        songs = [
            {"id": 1, "name": "ABCDEFGHIJ", "artist": "A", "pic_url": ""},
        ]
        matched, closest, score = best_match("我爱你", songs, threshold=0.4)
        assert matched is None
        assert closest is not None
        assert closest["id"] == 1

    def test_empty_songs_returns_none(self):
        matched, closest, score = best_match("keyword", [])
        assert matched is None
        assert closest is None
        assert score == 0.0

    def test_custom_threshold(self):
        songs = [
            {"id": 1, "name": "我爱你很多很多", "artist": "A", "pic_url": ""},
        ]
        matched, closest, score = best_match("我爱你", songs, threshold=0.99)
        assert matched is None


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
    async def test_returns_none_when_both_sources_fail(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(500)
        )
        respx.get(config.QQ_SEARCH_URL).mock(
            return_value=httpx.Response(500)
        )
        result = await search_song("我爱你")
        assert result is None

    @respx.mock
    async def test_returns_none_on_timeout(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            side_effect=httpx.TimeoutException("timeout")
        )
        respx.get(config.QQ_SEARCH_URL).mock(
            side_effect=httpx.TimeoutException("timeout")
        )
        result = await search_song("我爱你")
        assert result is None

    @respx.mock
    async def test_falls_back_to_qq_on_netease_failure(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(500)
        )
        respx.get(config.QQ_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "song": {
                            "list": [
                                {
                                    "songid": 200,
                                    "songname": "我爱你",
                                    "songmid": "abc123",
                                    "singer": [{"name": "QQ歌手"}],
                                }
                            ]
                        }
                    }
                },
            )
        )
        result = await search_song("我爱你")
        assert result is not None
        assert result["id"] == 200
        assert result["source"] == "qq"

    @respx.mock
    async def test_returns_none_when_no_match(self):
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={"result": {"songs": []}, "code": 200},
            )
        )
        respx.get(config.QQ_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={"data": {"song": {"list": []}}},
            )
        )
        result = await search_song("不存在的歌")
        assert result is None

    @respx.mock
    async def test_returns_closest_fallback(self):
        """When no exact match passes threshold, return the closest result."""
        respx.post(config.NETEASE_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "result": {
                        "songs": [
                            {
                                "id": 50,
                                "name": "我爱你不是因为你美丽",
                                "artists": [{"name": "A"}],
                                "album": {"picUrl": ""},
                            }
                        ],
                    },
                    "code": 200,
                },
            )
        )
        respx.get(config.QQ_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={"data": {"song": {"list": []}}},
            )
        )
        result = await search_song("我爱你")
        # Should return the closest NetEase result as fallback
        assert result is not None
        assert result["id"] == 50
