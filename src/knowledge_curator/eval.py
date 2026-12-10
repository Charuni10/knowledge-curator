"""Evaluation suite scoring summarization faithfulness, categorization accuracy,
and retrieval relevance — the same eval dimensions as the Opik suite on the
resume, run here against this project's own pipeline instead of Autodesk's.

The harness logic (case iteration, thresholds, latency timing) is pure and
tested with fake scorers in CI. Live scoring needs a real judge LLM (Opik's
Hallucination/AnswerRelevance metrics via local Ollama, no API key or Opik
account needed thanks to `track=False`) — run `python -m knowledge_curator eval`
for that.
"""

from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.enrich import enrich_resource
from knowledge_curator.llm.base import LLMClient
from knowledge_curator.models import ResourceStore
from knowledge_curator.rag import answer_question, embed_resource, retrieve

HALLUCINATION_THRESHOLD = 0.5  # Opik Hallucination: 0 = faithful, 1 = hallucinated
RELEVANCE_THRESHOLD = 0.5  # Opik AnswerRelevance: 1 = relevant

SUMMARIZATION_DATASET = [
    {
        "name": "rag-explainer",
        "content": (
            "Retrieval-augmented generation (RAG) combines a retriever with a language model "
            "so responses are grounded in retrieved documents rather than relying purely on the "
            "model's parametric memory. This improves factual accuracy for knowledge the model "
            "was never trained on."
        ),
    },
    {
        "name": "mcp-explainer",
        "content": (
            "Model Context Protocol (MCP) lets agents discover and call tools across different "
            "systems. Instead of hardcoding integrations per agent, you expose a tool server once "
            "and any MCP-compatible client can use it."
        ),
    },
]

CATEGORIZATION_DATASET = [
    {"name": "rag-content", "content": SUMMARIZATION_DATASET[0]["content"], "expected_category": "RAG"},
    {
        "name": "mcp-content",
        "content": SUMMARIZATION_DATASET[1]["content"],
        "expected_category": "MCP (Model Context Protocol)",
    },
]

RETRIEVAL_DATASET = [
    {
        "name": "what-is-mcp",
        "seed_title": "MCP Explainer",
        "seed_content": SUMMARIZATION_DATASET[1]["content"],
        "question": "What is MCP used for?",
    },
]


@dataclass
class EvalCaseResult:
    name: str
    score: float
    passed: bool
    latency_seconds: float
    reason: str = ""


@dataclass
class EvalReport:
    results: list[EvalCaseResult]

    @property
    def pass_rate(self) -> float:
        if not self.results:
            return 1.0
        return sum(1 for r in self.results if r.passed) / len(self.results)


class HallucinationScorer(Protocol):
    def score_summary(self, content: str, summary: str) -> tuple[float, str]: ...


class RelevanceScorer(Protocol):
    def score_relevance(self, question: str, answer: str, context: list[str]) -> tuple[float, str]: ...


def run_summarization_eval(llm_client: LLMClient, scorer: HallucinationScorer) -> EvalReport:
    """Score whether each generated summary is faithful to its source content."""
    results = []
    for case in SUMMARIZATION_DATASET:
        start = time.monotonic()
        enrichment = enrich_resource(case["content"], llm_client)
        score, reason = scorer.score_summary(case["content"], enrichment.summary)
        elapsed = time.monotonic() - start
        results.append(
            EvalCaseResult(
                name=case["name"],
                score=score,
                passed=score <= HALLUCINATION_THRESHOLD,
                latency_seconds=elapsed,
                reason=reason,
            )
        )
    return EvalReport(results)


def run_categorization_eval(llm_client: LLMClient) -> EvalReport:
    """Score whether categorization lands on the expected taxonomy topic."""
    results = []
    for case in CATEGORIZATION_DATASET:
        start = time.monotonic()
        enrichment = enrich_resource(case["content"], llm_client)
        elapsed = time.monotonic() - start
        passed = enrichment.category == case["expected_category"]
        results.append(
            EvalCaseResult(
                name=case["name"],
                score=1.0 if passed else 0.0,
                passed=passed,
                latency_seconds=elapsed,
                reason=f"got {enrichment.category!r}, expected {case['expected_category']!r}",
            )
        )
    return EvalReport(results)


def run_retrieval_eval(
    llm_client: LLMClient,
    embedding_client: EmbeddingClient,
    scorer: RelevanceScorer,
) -> EvalReport:
    """Score whether the RAG pipeline's answer is relevant to the retrieved context."""
    results = []
    with tempfile.TemporaryDirectory() as tmp_dir:
        store = ResourceStore(Path(tmp_dir) / "eval.db")
        try:
            for case in RETRIEVAL_DATASET:
                resource = store.add(
                    f"eval://{case['name']}", "blog", case["seed_title"], case["seed_content"]
                )
                embed_resource(resource, embedding_client, store)

            for case in RETRIEVAL_DATASET:
                start = time.monotonic()
                retrieved = retrieve(case["question"], store, embedding_client, top_k=3)
                answer = answer_question(case["question"], store, embedding_client, llm_client, top_k=3)
                elapsed = time.monotonic() - start

                context = [chunk.text for chunk in retrieved]
                score, reason = scorer.score_relevance(case["question"], answer.text, context)
                results.append(
                    EvalCaseResult(
                        name=case["name"],
                        score=score,
                        passed=score >= RELEVANCE_THRESHOLD,
                        latency_seconds=elapsed,
                        reason=reason,
                    )
                )
        finally:
            store.close()
    return EvalReport(results)


class OpikHallucinationScorer:
    """Real Opik Hallucination metric. Needs a reachable judge LLM (default: local Ollama)."""

    def __init__(self, model: str = "ollama/mistral"):
        from opik.evaluation.metrics import Hallucination

        self._metric = Hallucination(model=model, track=False)

    def score_summary(self, content: str, summary: str) -> tuple[float, str]:
        result = self._metric.score(
            input="Summarize the following content.", output=summary, context=[content]
        )
        return result.value, result.reason


class OpikRelevanceScorer:
    """Real Opik AnswerRelevance metric. Needs a reachable judge LLM (default: local Ollama)."""

    def __init__(self, model: str = "ollama/mistral"):
        from opik.evaluation.metrics import AnswerRelevance

        self._metric = AnswerRelevance(model=model, track=False)

    def score_relevance(self, question: str, answer: str, context: list[str]) -> tuple[float, str]:
        result = self._metric.score(input=question, output=answer, context=context)
        return result.value, result.reason
