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
