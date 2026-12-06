"""Command-line interface: `python -m knowledge_curator <command>`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from knowledge_curator.enrich import enrich_resource
from knowledge_curator.ingest import extract_blog, extract_youtube
from knowledge_curator.llm import get_client
from knowledge_curator.models import Resource, ResourceStore


def _classify_url(url: str) -> str:
    if "youtube.com" in url or "youtu.be" in url:
        return "youtube"
    return "blog"


def _enrich_and_report(resource: Resource, store: ResourceStore, skip_llm: bool) -> None:
    print(f"added [{resource.source_type}] {resource.title or resource.url}")
    print(f"  {len(resource.content)} chars extracted -> {store.db_path}")

    if skip_llm:
        return

    try:
        client = get_client()
        enrichment = enrich_resource(resource.content, client)
    except (RuntimeError, ValueError) as exc:
        print(f"  warning: enrichment skipped ({exc})", file=sys.stderr)
        return

    store.set_enrichment(
        resource.id,
        enrichment.summary,
        enrichment.key_points,
        enrichment.category,
        enrichment.is_new_category,
    )
    new_tag = " (new category)" if enrichment.is_new_category else ""
    print(f"  category: {enrichment.category}{new_tag}")
    print(f"  summary: {enrichment.summary}")


def add_command(args: argparse.Namespace) -> int:
    source_type = _classify_url(args.url)

    try:
        if source_type == "youtube":
            extracted = extract_youtube(args.url)
            title = None
            content = extracted.text
        else:
            extracted = extract_blog(args.url)
            title = extracted.title
            content = extracted.text
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    store = ResourceStore(args.db)
    resource = store.add(args.url, source_type, title, content)
    _enrich_and_report(resource, store, args.skip_llm)
    store.close()
    return 0


def add_text_command(args: argparse.Namespace) -> int:
    """Ingest manually-pasted content (e.g. a LinkedIn post) with no live fetch."""
    content = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()

    if not content.strip():
        print("error: no content provided (pass --file or pipe text on stdin)", file=sys.stderr)
        return 1

    store = ResourceStore(args.db)
    resource = store.add(args.url, "linkedin", args.title, content)
    _enrich_and_report(resource, store, args.skip_llm)
    store.close()
    return 0


def list_command(args: argparse.Namespace) -> int:
    store = ResourceStore(args.db)
    resources = store.list()
    store.close()

    if not resources:
        print("no resources saved yet")
        return 0

    for resource in resources:
        title = resource.title or "(untitled)"
        category = f" [{resource.category}]" if resource.category else ""
        print(f"[{resource.source_type}]{category} {title} — {resource.url}")
        if resource.summary:
            print(f"    {resource.summary}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="knowledge_curator")
    parser.add_argument("--db", default="knowledge.db", help="path to the SQLite store")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="ingest a blog or YouTube URL")
    add_parser.add_argument("url")
    add_parser.add_argument(
        "--skip-llm", action="store_true", help="skip summarization/categorization"
    )
    add_parser.set_defaults(func=add_command)

    add_text_parser = subparsers.add_parser(
        "add-text", help="ingest pasted content (e.g. a LinkedIn post) with no live fetch"
    )
    add_text_parser.add_argument("url", help="a URL to associate with this content, for reference")
    add_text_parser.add_argument("--title", default=None)
    add_text_parser.add_argument(
        "--file", default=None, help="read pasted content from a file instead of stdin",
    )
    add_text_parser.add_argument(
        "--skip-llm", action="store_true", help="skip summarization/categorization"
    )
    add_text_parser.set_defaults(func=add_text_command)

    list_parser = subparsers.add_parser("list", help="list saved resources")
    list_parser.set_defaults(func=list_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
