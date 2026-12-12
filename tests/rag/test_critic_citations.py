"""CriticAgent: a cross-referenced article number inside another article's text
is not evidence for citing that article.
"""
from agents.retriever import Evidence
from agents.writer import Draft
from core.models import Chunk, ScoredChunk
from rag.query_processing.query_analysis import analyze_query
from rag.validation.critic import CriticAgent


def _evidence(number: int, text: str) -> Evidence:
    return Evidence(
        analysis=analyze_query("سؤال"),
        chunks=[
            ScoredChunk(
                chunk=Chunk(
                    chunk_id=f"article_{number}_p0",
                    text=text,
                    article_ids=[f"article_{number}"],
                    metadata={"number": number},
                ),
                score=1.0,
            )
        ],
    )


def test_number_mentioned_inside_evidence_text_is_not_allowed():
    # Article 150's text cross-references article 163, but only 150 was retrieved.
    evidence = _evidence(150, "وتسري أحكام المادة 163 على هذه الحالة. " * 20)
    draft = Draft(answer="وفقاً للمادة 163 يكون التعويض كاملاً.", citations=[], contexts=[])
    verdict = CriticAgent(min_grounding=0.0).run(draft, evidence)
    assert "phantom_citation" in verdict.issues
    assert verdict.passed is False


def test_retrieved_article_citation_passes():
    evidence = _evidence(150, "نص المادة 150 حول بطلان الالتزام. " * 20)
    draft = Draft(answer="وفقاً للمادة 150 يبطل الالتزام.", citations=[], contexts=[])
    verdict = CriticAgent(min_grounding=0.0).run(draft, evidence)
    assert "phantom_citation" not in verdict.issues
