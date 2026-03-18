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
    """Extract normalized song info from a NetEase search response."""
    songs_raw = data.get("result", {}).get("songs") or []
    songs: list[dict[str, Any]] = []

    for song in songs_raw:
        if "id" not in song or "name" not in song:
            continue

        artist_names = [artist.get("name", "") for artist in song.get("artists", [])]
        songs.append(
            {
                "id": song["id"],
                "name": song["name"],
                "artist": " / ".join(name for name in artist_names if name),
                "pic_url": song.get("album", {}).get("picUrl", ""),
            }
        )

    return songs


def best_match(
    keyword: str,
    songs: list[dict[str, Any]],
    threshold: float = MATCH_THRESHOLD,
) -> dict[str, Any] | None:
    """Return the song with the best fuzzy match score above the threshold."""
    if not songs:
        return None

    scored = [
        (song, SequenceMatcher(None, keyword, song["name"]).ratio()) for song in songs
    ]
    scored.sort(key=lambda item: item[1], reverse=True)
    best_song, best_score = scored[0]
    if best_score < threshold:
        return None
    return best_song


async def search_song(keyword: str) -> dict[str, Any] | None:
    """Search NetEase Cloud Music and return the best matching song."""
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
