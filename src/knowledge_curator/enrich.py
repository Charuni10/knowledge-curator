"""Summarize and categorize ingested content via an LLMClient.

Combined into a single call (summary + key points + category) since local
models are slow — one round trip beats three.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from knowledge_curator.llm.base import LLMClient

TAXONOMY = [
    "RAG",
    "AI Agents",
    "LLM Evaluation",
    "Prompt Engineering",
    "MCP (Model Context Protocol)",
    "Vector Databases & Embeddings",
    "Fine-tuning & Training",
    "LLMOps & Deployment",
]

SYSTEM_PROMPT = (
    "You are a precise research assistant. You read technical content and respond with "
    "ONLY a single JSON object, no other text, no markdown fences."
)

PROMPT_TEMPLATE = """Read the following content and respond with exactly one JSON object with
these keys:
- "summary": a 2-3 sentence summary of the content
- "key_points": a list of 3-5 short bullet-point takeaways
- "category": the single best-fitting topic for this content
- "is_new_category": true if none of the existing topics fit well and you had to invent one

Existing topics to prefer when they fit:
{taxonomy}

Content:
\"\"\"
{content}
\"\"\"

Respond with ONLY the JSON object."""


@dataclass
class Enrichment:
    summary: str
    key_points: list[str]
    category: str
    is_new_category: bool


def _extract_json_object(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"no JSON object found in LLM response: {text!r}")
    return json.loads(match.group(0))


def enrich_resource(content: str, client: LLMClient, max_chars: int = 8000) -> Enrichment:
    """Summarize and categorize a resource's extracted text content."""
    truncated = content[:max_chars]
    prompt = PROMPT_TEMPLATE.format(
        taxonomy="\n".join(f"- {topic}" for topic in TAXONOMY),
        content=truncated,
    )

    raw = client.complete(prompt, system=SYSTEM_PROMPT)
    data = _extract_json_object(raw)

    return Enrichment(
        summary=str(data["summary"]),
        key_points=[str(point) for point in data.get("key_points", [])],
        category=str(data["category"]),
        is_new_category=bool(data.get("is_new_category", False)),
    )
