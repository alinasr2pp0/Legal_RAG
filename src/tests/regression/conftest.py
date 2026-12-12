"""Fixture for deterministic legal regression tests.

Mocks OpenAICompatLLMClient.generate so tests do not rely on an external Ollama daemon.
"""

from __future__ import annotations

import pytest

from core.models import Citation, RagAnswer, ScoredChunk
from rag.generation.llm_client import OpenAICompatLLMClient


def fake_generate(
    self: OpenAICompatLLMClient,
    question: str,
    contexts: list[ScoredChunk],
    feedback: str | None = None,
) -> RagAnswer:
    citations: list[Citation] = []
    cites_text: list[str] = []
    for c in contexts:
        n = c.chunk.metadata.get("number")
        if n:
            citations.append(
                Citation(
                    article_id=f"article_{n}",
                    article_number=int(n),
                    snippet=c.chunk.text[:100],
                )
            )
            cites_text.append(f"المادة {n}")

    summary = "وفقا للمواد " + " و ".join(cites_text[:3]) + ": " + (contexts[0].chunk.text[:200] if contexts else "")
    return RagAnswer(
        question=question,
        answer=summary,
        contexts=[c.chunk.text for c in contexts],
        citations=citations,
    )


@pytest.fixture(autouse=True)
def mock_regression_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(OpenAICompatLLMClient, "generate", fake_generate)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """These tests build the real pipeline (embedded Qdrant + serving corpus).

    That store allows a single process, so they are integration tests: excluded
    from the default run and opted into with `pytest -m integration`.
    """
    for item in items:
        if "tests/regression" in str(item.path).replace("\\", "/"):
            item.add_marker(pytest.mark.integration)
