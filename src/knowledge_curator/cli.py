"""Command-line interface: `python -m knowledge_curator <command>`."""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv

from knowledge_curator.embeddings import get_embedding_client
from knowledge_curator.enrich import enrich_resource
from knowledge_curator.eval import (
    OpikHallucinationScorer,
    OpikRelevanceScorer,
    run_categorization_eval,
    run_retrieval_eval,
    run_summarization_eval,
)
from knowledge_curator.graph import get_graph_client
from knowledge_curator.ingest import classify_url, extract_blog, extract_youtube
from knowledge_curator.llm import get_client
from knowledge_curator.models import Resource, ResourceStore
from knowledge_curator.rag import answer_question, embed_resource
from knowledge_curator.study_path import generate_study_path, place_new_topic, seed_taxonomy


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

    try:
        embedding_client = get_embedding_client()
        chunk_count = embed_resource(resource, embedding_client, store)
    except RuntimeError as exc:
        print(f"  warning: embedding skipped ({exc})", file=sys.stderr)
        return

    print(f"  embedded {chunk_count} chunk(s) for search/chat")


def add_command(args: argparse.Namespace) -> int:
    source_type = classify_url(args.url)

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


def study_path_command(args: argparse.Namespace) -> int:
    store = ResourceStore(args.db)
    resources = store.list()
    store.close()

    categories = sorted({r.category for r in resources if r.category})
    if not categories:
        print("no categorized resources yet — run `add` without --skip-llm first")
        return 0

    try:
        graph_client = get_graph_client()
        seed_taxonomy(graph_client)

        existing_topics = set(graph_client.topics())
        new_categories = [c for c in categories if c not in existing_topics]
        if new_categories:
            llm_client = get_client()
            for category in new_categories:
                place_new_topic(category, graph_client, llm_client)

        order = generate_study_path(graph_client)
    except Exception as exc:
        # Broad on purpose: the graph backend (e.g. the neo4j driver) raises its
        # own exception hierarchy, not RuntimeError, when it can't connect.
        print(f"error: study path unavailable ({exc})", file=sys.stderr)
        return 1

    by_category: dict[str, list[Resource]] = defaultdict(list)
    for resource in resources:
        if resource.category:
            by_category[resource.category].append(resource)

    print("Recommended study order:")
    position = 1
    for topic in order:
        items = by_category.get(topic)
        if not items:
            continue
        print(f"{position}. {topic}")
        for resource in items:
            print(f"   - {resource.title or resource.url}")
        position += 1
    return 0


def ask_command(args: argparse.Namespace) -> int:
    store = ResourceStore(args.db)

    try:
        embedding_client = get_embedding_client()
        llm_client = get_client()
        answer = answer_question(args.question, store, embedding_client, llm_client, top_k=args.top_k)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        store.close()
        return 1

    store.close()

    print(answer.text)
    if answer.sources:
        print("\nSources:")
        for resource in answer.sources:
            print(f"  - {resource.title or resource.url} ({resource.url})")
    return 0


def eval_command(args: argparse.Namespace) -> int:
    """Run the Opik evaluation suite: summarization faithfulness, categorization
    accuracy, and retrieval relevance, against this project's own pipeline.
    Needs Ollama running locally (judge model + embeddings + enrichment)."""
    judge_model = os.environ.get("KC_EVAL_JUDGE_MODEL", "ollama/mistral")
    llm_client = get_client()
    embedding_client = get_embedding_client()

    reports = {
        "summarization (hallucination)": run_summarization_eval(
            llm_client, OpikHallucinationScorer(judge_model)
        ),
        "categorization (accuracy)": run_categorization_eval(llm_client),
        "retrieval (relevance)": run_retrieval_eval(
            llm_client, embedding_client, OpikRelevanceScorer(judge_model)
        ),
    }

    all_passed = True
    for name, report in reports.items():
        print(f"\n{name}: {report.pass_rate:.0%} pass rate")
        for result in report.results:
            status = "PASS" if result.passed else "FAIL"
            print(f"  [{status}] {result.name}  score={result.score:.2f}  latency={result.latency_seconds:.2f}s")
            if not result.passed:
                print(f"         reason: {result.reason}")
                all_passed = False

    return 0 if all_passed else 1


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

    study_path_parser = subparsers.add_parser(
        "study-path", help="show saved resources in recommended prerequisite order"
    )
    study_path_parser.set_defaults(func=study_path_command)

    ask_parser = subparsers.add_parser("ask", help="ask a question over your saved resources")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--top-k", type=int, default=5, help="number of chunks to retrieve")
    ask_parser.set_defaults(func=ask_command)

    eval_parser = subparsers.add_parser(
        "eval", help="run the Opik evaluation suite (needs Ollama running)"
    )
    eval_parser.set_defaults(func=eval_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
