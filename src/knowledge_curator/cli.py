"""Command-line interface: `python -m knowledge_curator <command>`.

A thin HTTP client over the backend/ FastAPI app (the single source of truth for
resources/chunks/study-path now) -- login once, then every other command just calls
the API with the cached token. `eval` is the one exception: it exercises this
project's own pipeline logic directly, not per-user data, so it needs no login.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from dotenv import load_dotenv

from knowledge_curator.api_client import ApiClient, ApiError, NotLoggedInError
from knowledge_curator.embeddings import get_embedding_client
from knowledge_curator.eval import (
    OpikHallucinationScorer,
    OpikRelevanceScorer,
    run_categorization_eval,
    run_retrieval_eval,
    run_summarization_eval,
)
from knowledge_curator.llm import get_client


def _print_resource(resource: dict) -> None:
    title = resource["title"] or "(untitled)"
    category = f" [{resource['category']}]" if resource["category"] else ""
    print(f"[{resource['source_type']}]{category} {title} — {resource['url']}")
    if resource["summary"]:
        print(f"    {resource['summary']}")


def login_command(args: argparse.Namespace) -> int:
    email = args.email or input("Email: ")
    password = args.password or getpass.getpass("Password: ")

    client = ApiClient(base_url=args.api_url)
    try:
        client.login(email, password)
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print("logged in")
    return 0


def add_command(args: argparse.Namespace) -> int:
    client = ApiClient(base_url=args.api_url)
    try:
        resource = client.add_resource(url=args.url)
    except (ApiError, NotLoggedInError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    _print_resource(resource)
    return 0


def add_text_command(args: argparse.Namespace) -> int:
    """Ingest manually-pasted content (e.g. a LinkedIn post) with no live fetch."""
    import pathlib

    content = (
        pathlib.Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    )

    if not content.strip():
        print("error: no content provided (pass --file or pipe text on stdin)", file=sys.stderr)
        return 1

    client = ApiClient(base_url=args.api_url)
    try:
        resource = client.add_resource(text=content, title=args.title)
    except (ApiError, NotLoggedInError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    _print_resource(resource)
    return 0


def list_command(args: argparse.Namespace) -> int:
    client = ApiClient(base_url=args.api_url)
    try:
        resources = client.list_resources()
    except (ApiError, NotLoggedInError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not resources:
        print("no resources saved yet")
        return 0

    for resource in resources:
        _print_resource(resource)
    return 0


def study_path_command(args: argparse.Namespace) -> int:
    client = ApiClient(base_url=args.api_url)
    try:
        topics = client.get_study_path()
    except (ApiError, NotLoggedInError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    topics_with_resources = [t for t in topics if t["resources"]]
    if not topics_with_resources:
        print("no categorized resources yet — run `add` first")
        return 0

    print("Recommended study order:")
    for position, topic in enumerate(topics_with_resources, start=1):
        print(f"{position}. {topic['topic']}")
        for resource in topic["resources"]:
            print(f"   - {resource['title'] or resource['url']}")
    return 0


def ask_command(args: argparse.Namespace) -> int:
    client = ApiClient(base_url=args.api_url)
    try:
        answer = client.ask(args.question, resource_id=args.resource_id, top_k=args.top_k)
    except (ApiError, NotLoggedInError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(answer["text"])
    if answer["sources"]:
        print("\nSources:")
        for resource in answer["sources"]:
            print(f"  - {resource['title'] or resource['url']} ({resource['url']})")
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
    parser.add_argument(
        "--api-url", default=None, help="backend base URL (default: http://127.0.0.1:8000)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    login_parser = subparsers.add_parser("login", help="log in to the backend, caching a token")
    login_parser.add_argument("--email", default=None)
    login_parser.add_argument("--password", default=None)
    login_parser.set_defaults(func=login_command)

    add_parser = subparsers.add_parser("add", help="ingest a blog or YouTube URL")
    add_parser.add_argument("url")
    add_parser.set_defaults(func=add_command)

    add_text_parser = subparsers.add_parser(
        "add-text", help="ingest pasted content (e.g. a LinkedIn post) with no live fetch"
    )
    add_text_parser.add_argument("--title", default=None)
    add_text_parser.add_argument(
        "--file", default=None, help="read pasted content from a file instead of stdin",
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
    ask_parser.add_argument(
        "--resource-id", default=None, help="scope the question to one saved resource"
    )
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
