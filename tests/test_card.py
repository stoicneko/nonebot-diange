from plugins.music_search.card import build_music_segment


class TestBuildMusicSegment:
    def test_builds_netease_segment(self):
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

    def test_builds_qq_segment(self):
        song = {
            "id": 200,
            "name": "测试歌曲",
            "artist": "QQ歌手",
            "songmid": "abc123",
            "pic_url": "",
            "source": "qq",
        }
        seg = build_music_segment(song)
        assert seg.type == "music"
        assert seg.data["type"] == "custom"
        assert seg.data["title"] == "测试歌曲"
        assert seg.data["content"] == "QQ歌手"
        assert seg.data["url"] == "https://y.qq.com/n/ryqq/songDetail/abc123"
        assert seg.data["audio"] == "https://ws.stream.qqmusic.qq.com/C100abc123.m4a"

    def test_defaults_to_netease_source(self):
        song = {"id": 1, "name": "Test", "artist": "X", "pic_url": ""}
        seg = build_music_segment(song)
        assert seg.data["url"] == "https://music.163.com/song?id=1"
