"""CitationValidator must validate *citations*, not the evidence pool.

Regression: retrieved article numbers used to be merged into the cited set,
which made a phantom citation indistinguishable from a real one and left
``corpus_exists`` permanently ``True``.
"""
from core.models import Chunk, ScoredChunk
from rag.validation.citation_validator import CitationValidator, ResponseState


def _chunk(number: int, text: str = "نص المادة") -> ScoredChunk:
    return ScoredChunk(
        chunk=Chunk(
            chunk_id=f"article_{number}_p0",
            text=text,
            article_ids=[f"article_{number}"],
            metadata={"number": number},
        ),
        score=1.0,
    )


def _validator(*numbers: int) -> CitationValidator:
    return CitationValidator([{"metadata": {"number": n}} for n in numbers])


def test_uncited_retrieved_articles_are_not_reported_as_citations():
    report = _validator(1, 2).validate_answer(
        question="ما حكم الالتزام؟",
        answer="الإجابة تعتمد على المادة 1 فقط.",
        evidence_chunks=[_chunk(1), _chunk(2)],
        critic_passed=True,
    )
    assert report.cited_articles == [1]
    assert report.unsupported_claims == []
    assert report.state is ResponseState.ANSWER_SUPPORTED


def test_phantom_citation_is_flagged_even_when_evidence_is_retrieved():
    report = _validator(1).validate_answer(
        question="ما حكم الالتزام؟",
        answer="وفقاً للمادة 999 فإن الالتزام يسقط.",
        evidence_chunks=[_chunk(1)],
        critic_passed=True,
    )
    assert report.state is ResponseState.HUMAN_REVIEW_REQUIRED
    assert report.is_valid is False
    assert report.unsupported_claims
    assert report.claims[0].corpus_exists is False


def test_corpus_membership_is_reported():
    report = _validator(163).validate_answer(
        question="ما هو التعويض؟",
        answer="تنص المادة 163 على التعويض.",
        evidence_chunks=[_chunk(163)],
        critic_passed=True,
    )
    assert report.claims[0].corpus_exists is True
    assert report.state is ResponseState.ANSWER_SUPPORTED


def test_theft_scenario_with_lessor_privilege_fails_party_separation():
    report = _validator(1143).validate_answer(
        question="سُرقت سيارة فهل يستردها المالك؟",
        answer="تطبق المادة 1143 في هذه الحالة.",
        evidence_chunks=[_chunk(1143)],
        critic_passed=True,
    )
    assert report.party_separation_passed is False
    assert report.state is ResponseState.HUMAN_REVIEW_REQUIRED


def test_refusal_is_insufficient_evidence_but_valid():
    report = _validator(1).validate_answer(
        question="سؤال",
        answer="لا توجد نصوص كافية للإجابة.",
        evidence_chunks=[_chunk(1)],
        critic_passed=True,
        is_refusal=True,
    )
    assert report.state is ResponseState.INSUFFICIENT_EVIDENCE
    assert report.is_valid is True
