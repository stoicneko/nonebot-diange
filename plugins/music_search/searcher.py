from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

import httpx

from plugins.music_search.config import (
    MATCH_THRESHOLD,
    NETEASE_SEARCH_URL,
    QQ_SEARCH_URL,
    REQUEST_TIMEOUT,
    SEARCH_LIMIT,
)


class SearchAPIError(Exception):
    """Raised when the NetEase search API call fails."""


def parse_songs(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract normalized song info from a NetEase search response."""
    songs_raw = data.get("result", {}).get("songs") or []
    songs: list[dict[str, Any]] = []

    for song in songs_raw:
        if "id" not in song or "name" not in song:
            continue

        artist_names = [artist.get("name", "") for artist in song.get("artists", [])]
        album = song.get("album", {})
        pic_url = album.get("picUrl") or ""
        if not pic_url:
            pic_id = album.get("picId")
            if pic_id:
                pic_url = f"https://p1.music.126.net/{pic_id}/{pic_id}.jpg"
        songs.append(
            {
                "id": song["id"],
                "name": song["name"],
                "artist": " / ".join(name for name in artist_names if name),
                "pic_url": pic_url,
            }
        )

    return songs


def best_match(
    keyword: str,
    songs: list[dict[str, Any]],
    threshold: float = MATCH_THRESHOLD,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, float]:
    """Return (match_above_threshold, closest_match, closest_score).

    If the best score >= threshold, match_above_threshold is set.
    closest_match is always the top-scored song regardless of threshold.
    """
    if not songs:
        return None, None, 0.0

    scored = [
        (song, SequenceMatcher(None, keyword, song["name"]).ratio()) for song in songs
    ]
    scored.sort(key=lambda item: item[1], reverse=True)
    best_song, best_score = scored[0]
    if best_score >= threshold:
        return best_song, best_song, best_score
    return None, best_song, best_score


def parse_songs_qq(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract normalized song info from a QQ Music search response."""
    songs_raw = data.get("data", {}).get("song", {}).get("list") or []
    songs: list[dict[str, Any]] = []

    for song in songs_raw:
        song_id = song.get("songid")
        song_name = song.get("songname")
        if not song_id or not song_name:
            continue

        artist_names = [s.get("name", "") for s in song.get("singer", [])]
        songs.append(
            {
                "id": song_id,
                "name": song_name,
                "songmid": song.get("songmid", ""),
                "artist": " / ".join(name for name in artist_names if name),
                "source": "qq",
            }
        )

    return songs


async def _search_netease(keyword: str) -> list[dict[str, Any]]:
    """Fetch song list from NetEase API."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.post(
            NETEASE_SEARCH_URL,
            data={"s": keyword, "type": 1, "limit": SEARCH_LIMIT, "offset": 0},
            headers={"Referer": "https://music.163.com"},
        )
        response.raise_for_status()
    songs = parse_songs(response.json())
    for s in songs:
        s["source"] = "163"
    return songs


async def _search_qq(keyword: str) -> list[dict[str, Any]]:
    """Fetch song list from QQ Music API."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            QQ_SEARCH_URL,
            params={
                "w": keyword,
                "p": 1,
                "n": SEARCH_LIMIT,
                "format": "json",
                "t": 0,
            },
            headers={"Referer": "https://y.qq.com"},
        )
        response.raise_for_status()
    return parse_songs_qq(response.json())


async def search_song(keyword: str) -> dict[str, Any] | None:
    """Search NetEase first, fall back to QQ Music. Return closest if neither passes threshold."""
    fallback: dict[str, Any] | None = None
    fallback_score = 0.0

    # Try NetEase
    try:
        songs = await _search_netease(keyword)
        matched, closest, score = best_match(keyword, songs)
        if matched is not None:
            return matched
        if score > fallback_score and closest is not None:
            fallback, fallback_score = closest, score
            fallback["source"] = "163"
    except httpx.HTTPError:
        pass

    # Try QQ Music
    try:
        songs = await _search_qq(keyword)
        matched, closest, score = best_match(keyword, songs)
        if matched is not None:
            return matched
        if score > fallback_score and closest is not None:
            fallback, fallback_score = closest, score
    except httpx.HTTPError:
        pass

    return fallback
