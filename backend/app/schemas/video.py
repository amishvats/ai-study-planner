from pydantic import BaseModel


class VideoRead(BaseModel):
    video_id: str
    title: str
    channel: str
    thumbnail: str
    url: str


class TopicVideos(BaseModel):
    videos: list[VideoRead]
    # Always present: a plain YouTube search for this topic. It is the fallback when there is no API key.
    search_url: str
    configured: bool          # is a YouTube API key set up on the server?
    message: str | None = None  # why there are no videos (quota used up, network trouble...)
