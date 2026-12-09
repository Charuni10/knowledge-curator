"""Source-specific ingestion extractors."""

from knowledge_curator.ingest.blog import extract_blog
from knowledge_curator.ingest.youtube import extract_youtube

__all__ = ["extract_blog", "extract_youtube", "classify_url"]


def classify_url(url: str) -> str:
    """Route a URL to the ingestion path that can handle it."""
    if "youtube.com" in url or "youtu.be" in url:
        return "youtube"
    return "blog"
