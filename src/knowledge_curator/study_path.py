"""Place topics into the prerequisite graph and generate a recommended study order."""

from __future__ import annotations

import json
import re

from knowledge_curator.enrich import TAXONOMY
from knowledge_curator.graph.base import TopicGraphClient
from knowledge_curator.llm.base import LLMClient

# Hand-seeded prerequisite edges for the starter taxonomy, so the graph has a
# sensible shape before any LLM placement happens. Topics not listed here
# (e.g. "Prompt Engineering") are treated as roots with no prerequisites.
SEED_PREREQUISITES: dict[str, list[str]] = {
    "RAG": ["Vector Databases & Embeddings"],
    "AI Agents": ["Prompt Engineering"],
    "MCP (Model Context Protocol)": ["AI Agents"],
    "LLM Evaluation": ["Prompt Engineering"],
    "LLMOps & Deployment": ["LLM Evaluation"],
}

PLACEMENT_SYSTEM_PROMPT = (
    "You are a precise curriculum designer. Respond with ONLY a JSON array of strings, "
    "no other text, no markdown fences."
)

PLACEMENT_PROMPT_TEMPLATE = """A learner wants to study: "{new_topic}"

Existing topics already in their study plan:
{existing_topics}

Which of the existing topics (if any) should be learned BEFORE "{new_topic}"? Only list
topics that are genuine prerequisites, not just related topics.

Respond with ONLY a JSON array of topic name strings taken verbatim from the existing
topics list above. Use [] if none apply."""


def seed_taxonomy(client: TopicGraphClient) -> None:
    """Ensure every starter taxonomy topic exists with its hand-seeded prerequisites."""
    for topic in TAXONOMY:
        client.add_topic(topic)

    for topic, prerequisites in SEED_PREREQUISITES.items():
        for prerequisite in prerequisites:
            client.add_prerequisite(topic, prerequisite)


def _extract_json_array(text: str) -> list[str]:
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        raise ValueError(f"no JSON array found in LLM response: {text!r}")
    return [str(item) for item in json.loads(match.group(0))]


def place_new_topic(topic: str, client: TopicGraphClient, llm_client: LLMClient) -> None:
    """Add a topic not in the starter taxonomy, asking the LLM where it fits."""
    existing = [t for t in client.topics() if t != topic]
    client.add_topic(topic)

    if not existing:
        return

    prompt = PLACEMENT_PROMPT_TEMPLATE.format(
        new_topic=topic,
        existing_topics="\n".join(f"- {t}" for t in existing),
    )
    raw = llm_client.complete(prompt, system=PLACEMENT_SYSTEM_PROMPT)
    prerequisites = _extract_json_array(raw)

    for prerequisite in prerequisites:
        if prerequisite in existing:
            client.add_prerequisite(topic, prerequisite)


def generate_study_path(client: TopicGraphClient) -> list[str]:
    """Topological sort of the topic graph: prerequisites always precede dependents.

    If the graph has a cycle or a dangling reference (shouldn't happen given
    backends refuse cycle-creating edges, but defensive here too), remaining
    topics are appended in sorted order rather than raising, so a malformed
    graph never blocks the user from seeing a study path.
    """
    topics = client.topics()
    prereq_map = {topic: set(client.prerequisites_of(topic)) for topic in topics}

    ordered: list[str] = []
    emitted: set[str] = set()
    remaining = set(topics)

    while remaining:
        ready = sorted(t for t in remaining if prereq_map[t] <= emitted)
        if not ready:
            ordered.extend(sorted(remaining))
            break
        ordered.extend(ready)
        emitted.update(ready)
        remaining -= set(ready)

    return ordered
