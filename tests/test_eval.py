import json

from knowledge_curator.eval import (
    CATEGORIZATION_DATASET,
    RETRIEVAL_DATASET,
    SUMMARIZATION_DATASET,
    EvalReport,
    run_categorization_eval,
    run_retrieval_eval,
    run_summarization_eval,
)


class FakeLLMClient:
    def __init__(self, response: str):
        self.response = response

    def complete(self, prompt: str, system: str | None = None) -> str:
        return self.response


class FakeEmbeddingClient:
    def embed(self, text: str) -> list[float]:
        return [float(len(text) % 5), 1.0]


class FakeHallucinationScorer:
    def __init__(self, score: float):
        self.score_value = score

    def score_summary(self, content: str, summary: str) -> tuple[float, str]:
        return self.score_value, "fake reason"


class FakeRelevanceScorer:
    def __init__(self, score: float):
        self.score_value = score

    def score_relevance(self, question: str, answer: str, context: list[str]) -> tuple[float, str]:
        return self.score_value, "fake reason"


def _enrichment_response(category: str = "RAG") -> str:
    return json.dumps(
        {
            "summary": "fake summary",
            "key_points": [],
            "category": category,
            "is_new_category": False,
        }
    )


def test_run_summarization_eval_passes_with_low_hallucination_score():
    llm = FakeLLMClient(_enrichment_response())

    report = run_summarization_eval(llm, FakeHallucinationScorer(score=0.0))

    assert report.pass_rate == 1.0
    assert len(report.results) == len(SUMMARIZATION_DATASET)
    assert all(r.latency_seconds >= 0 for r in report.results)


def test_run_summarization_eval_fails_with_high_hallucination_score():
    llm = FakeLLMClient(_enrichment_response())

    report = run_summarization_eval(llm, FakeHallucinationScorer(score=0.9))

    assert report.pass_rate == 0.0
    assert all(not r.passed for r in report.results)


def test_run_categorization_eval_checks_exact_match_per_case():
    # Fake LLM always categorizes as "RAG"; only the matching dataset case should pass.
    llm = FakeLLMClient(_enrichment_response(category="RAG"))

    report = run_categorization_eval(llm)

    results_by_name = {r.name: r for r in report.results}
    assert results_by_name["rag-content"].passed is True
    assert results_by_name["mcp-content"].passed is False
    assert len(report.results) == len(CATEGORIZATION_DATASET)


def test_run_retrieval_eval_passes_with_high_relevance_score():
    llm = FakeLLMClient("a relevant answer")

    report = run_retrieval_eval(llm, FakeEmbeddingClient(), FakeRelevanceScorer(score=1.0))

    assert report.pass_rate == 1.0
    assert len(report.results) == len(RETRIEVAL_DATASET)


def test_run_retrieval_eval_fails_with_low_relevance_score():
    llm = FakeLLMClient("an irrelevant answer")

    report = run_retrieval_eval(llm, FakeEmbeddingClient(), FakeRelevanceScorer(score=0.1))

    assert report.pass_rate == 0.0


def test_eval_report_pass_rate_handles_empty_results():
    assert EvalReport(results=[]).pass_rate == 1.0
