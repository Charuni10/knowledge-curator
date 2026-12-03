"""Command-line interface: `python -m knowledge_curator <command>`."""

from __future__ import annotations

import argparse
import sys

from knowledge_curator.ingest import extract_blog, extract_youtube
from knowledge_curator.models import ResourceStore


def _classify_url(url: str) -> str:
    if "youtube.com" in url or "youtu.be" in url:
        return "youtube"
    return "blog"


def add_command(args: argparse.Namespace) -> int:
    store = ResourceStore(args.db)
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
    finally:
        store.close()

    store = ResourceStore(args.db)
    resource = store.add(args.url, source_type, title, content)
    store.close()

    print(f"added [{resource.source_type}] {resource.title or resource.url}")
    print(f"  {len(resource.content)} chars extracted -> {args.db}")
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
        print(f"[{resource.source_type}] {title} — {resource.url} ({len(resource.content)} chars)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="knowledge_curator")
    parser.add_argument("--db", default="knowledge.db", help="path to the SQLite store")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="ingest a blog or YouTube URL")
    add_parser.add_argument("url")
    add_parser.set_defaults(func=add_command)

    list_parser = subparsers.add_parser("list", help="list saved resources")
    list_parser.set_defaults(func=list_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
