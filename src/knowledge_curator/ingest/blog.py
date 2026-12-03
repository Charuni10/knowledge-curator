"""Blog/article text extraction via trafilatura."""

from __future__ import annotations

from dataclasses import dataclass

import trafilatura


@dataclass
class ExtractedArticle:
    title: str | None
    text: str


def extract_blog(url: str) -> ExtractedArticle:
    """Fetch a URL and extract its main article text, stripping nav/ads/boilerplate."""
    downloaded = trafilatura.fetch_url(url)
    if downloaded is None:
        raise ValueError(f"could not fetch content from {url!r}")

    text = trafilatura.extract(downloaded) or ""
    metadata = trafilatura.extract_metadata(downloaded)
    title = metadata.title if metadata else None

    if not text.strip():
        raise ValueError(f"no extractable article text found at {url!r}")

    return ExtractedArticle(title=title, text=text)


def extract_blog_from_html(html: str, title: str | None = None) -> ExtractedArticle:
    """Extract article text from raw HTML (used for local/offline testing)."""
    text = trafilatura.extract(html) or ""
    if not text.strip():
        raise ValueError("no extractable article text found in provided HTML")
    return ExtractedArticle(title=title, text=text)
