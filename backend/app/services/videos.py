"""Find study videos for a topic.

YouTube's free quota is small (about 100 searches a day), so:
  * we only search when a student asks for a topic's videos, never in bulk;
  * results are cached in `video_cache`, keyed by the normalised query and shared by all users;
  * failures are never cached, and the caller always gets a plain YouTube search link as a fallback.
"""

import re
from datetime import datetime, timedelta
from urllib.parse import quote_plus

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import VideoCache
from app.schemas.video import TopicVideos, VideoRead

CACHE_DAYS = 14
RESULTS = 4
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


class VideoSearchError(Exception):
    """Something went wrong talking to YouTube. The message is safe to show to the student."""


def build_query(subject_name: str, topic_title: str) -> str:
    return f"{subject_name} {topic_title} explained".strip()


def cache_key(query: str) -> str:
    return re.sub(r"\s+", " ", query.lower()).strip()[:300]


def search_link(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


async def fetch_youtube(query: str, api_key: str) -> list[dict]:
    """One YouTube search. Returns plain dicts (what we cache)."""
    params = {
        "part": "snippet", "type": "video", "q": query, "maxResults": RESULTS,
        "videoEmbeddable": "true", "safeSearch": "strict", "key": api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(SEARCH_URL, params=params)
    except httpx.TimeoutException:
        raise VideoSearchError("YouTube took too long to answer. Try again in a moment.")
    except httpx.HTTPError:
        raise VideoSearchError("Couldn't reach YouTube. Check your internet connection.")

    if resp.status_code == 403:
        reason = ""
        try:
            reason = resp.json()["error"]["errors"][0]["reason"]
        except (KeyError, IndexError, ValueError, TypeError):
            pass
        if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
            raise VideoSearchError("Today's free YouTube search limit is used up. It resets daily.")
        raise VideoSearchError("YouTube rejected the API key. Check that YouTube Data API v3 is enabled for it.")
    if resp.status_code == 400:
        raise VideoSearchError("YouTube says the API key is not valid.")
    if resp.status_code >= 400:
        raise VideoSearchError("YouTube had a problem. Try again later.")

    out = []
    for item in resp.json().get("items", []):
        vid = (item.get("id") or {}).get("videoId")
        snip = item.get("snippet") or {}
        if not vid:
            continue
        thumbs = snip.get("thumbnails") or {}
        thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
        out.append({"video_id": vid, "title": snip.get("title", ""), "channel": snip.get("channelTitle", ""), "thumbnail": thumb})
    return out


def _video(d: dict) -> VideoRead:
    return VideoRead(**d, url=f"https://www.youtube.com/watch?v={d['video_id']}")


async def videos_for_topic(db: AsyncSession, subject_name: str, topic_title: str, now: datetime) -> TopicVideos:
    query = build_query(subject_name, topic_title)
    link = search_link(query)
    api_key = settings.youtube_api_key
    if not api_key:
        return TopicVideos(videos=[], search_url=link, configured=False)

    key = cache_key(query)
    cached = await db.get(VideoCache, key)
    if cached and cached.fetched_at >= now - timedelta(days=CACHE_DAYS):
        return TopicVideos(videos=[_video(d) for d in cached.results], search_url=link, configured=True)

    try:
        results = await fetch_youtube(query, api_key)
    except VideoSearchError as e:
        return TopicVideos(videos=[], search_url=link, configured=True, message=str(e))

    if results:   # an empty answer is not worth remembering
        if cached:
            cached.results, cached.fetched_at = results, now
        else:
            db.add(VideoCache(query_key=key, results=results, fetched_at=now))
        await db.commit()
    return TopicVideos(videos=[_video(d) for d in results], search_url=link, configured=True,
                       message=None if results else "No videos found for this topic.")
