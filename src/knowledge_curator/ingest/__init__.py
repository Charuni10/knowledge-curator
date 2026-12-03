"""Source-specific ingestion extractors."""

from knowledge_curator.ingest.blog import extract_blog
from knowledge_curator.ingest.youtube import extract_youtube

__all__ = ["extract_blog", "extract_youtube"]
