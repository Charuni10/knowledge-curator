"""YouTube transcript extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi


@dataclass
class ExtractedVideo:
    video_id: str
    text: str


def parse_video_id(url: str) -> str:
    """Pull the video id out of common YouTube URL shapes."""
    parsed = urlparse(url)

    if parsed.hostname in ("youtu.be",):
        video_id = parsed.path.lstrip("/")
        if video_id:
            return video_id

    if parsed.hostname and "youtube.com" in parsed.hostname:
        if parsed.path == "/watch":
            query_id = parse_qs(parsed.query).get("v", [None])[0]
            if query_id:
                return query_id
        match = re.match(r"^/(embed|shorts)/([^/?]+)", parsed.path)
        if match:
            return match.group(2)

    raise ValueError(f"could not parse a YouTube video id from {url!r}")


def _fetch_transcript_chunks(video_id: str) -> list[str]:
    """Support both the pre-1.0 classmethod API and the 1.x instance API."""
    if hasattr(YouTubeTranscriptApi, "get_transcript"):
        chunks = YouTubeTranscriptApi.get_transcript(video_id)
        return [chunk["text"] for chunk in chunks]

    transcript = YouTubeTranscriptApi().fetch(video_id)
    return [snippet.text for snippet in transcript]


def extract_youtube(url: str) -> ExtractedVideo:
    """Fetch the transcript for a YouTube video and join it into plain text."""
    video_id = parse_video_id(url)
    text = " ".join(_fetch_transcript_chunks(video_id))

    if not text.strip():
        raise ValueError(f"no transcript available for video {video_id!r}")

    return ExtractedVideo(video_id=video_id, text=text)
