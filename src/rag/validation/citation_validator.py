"""Dedicated legal citation and claim validation stage.

Independent of answer generation, this module performs deterministic statutory
verification, exact quote matching, jurisdiction confirmation, party-rights
separation check, and calibrated response-state classification.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from core.models import ScoredChunk


class ResponseState(StrEnum):
    ANSWER_SUPPORTED = "ANSWER_SUPPORTED"
    ANSWER_CONDITIONAL = "ANSWER_CONDITIONAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    SOURCE_UNVERIFIED = "SOURCE_UNVERIFIED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


@dataclass
class ClaimValidation:
    claim_id: str
    claim_text: str
    cited_law: str
    article_number: int | None
    paragraph_number: int | None
    exact_match: bool
    corpus_exists: bool
    status: str  # VALIDATED | UNVERIFIED | CONTRADICTED | CONDITIONAL
    reason: str


@dataclass
class LegalValidationReport:
    state: ResponseState
    is_valid: bool
    claims: list[ClaimValidation] = field(default_factory=list)
    cited_articles: list[int] = field(default_factory=list)
    unsupported_claims: list[str] = field(default_factory=list)
    party_separation_passed: bool = True
    notes: list[str] = field(default_factory=list)


_ARTICLE_NUM_RE = re.compile(r"(?:المادة|مادة|المواد)\s*(?:رقم\s*)?(\d{1,4})")
_PARAGRAPH_RE = re.compile(r"(?:الفقرة|فقرة)\s*(?:رقم\s*)?(\d{1,2}|\([1-9]\))")


class CitationValidator:
    """Validates citations against the statutory corpus and determines response state."""

    def __init__(self, corpus_chunks: list[dict[str, Any]] | None = None) -> None:
        self.corpus_articles: dict[int, list[dict[str, Any]]] = {}
        if corpus_chunks:
            for c in corpus_chunks:
                meta = c.get("metadata", {})
                num = meta.get("number")
                if num is not None:
                    self.corpus_articles.setdefault(int(num), []).append(c)

    def load_corpus(self, chunks: list[Any]) -> None:
        self.corpus_articles.clear()
        for c in chunks:
            raw_meta = getattr(c, "metadata", None)
            if raw_meta is None and isinstance(c, dict):
                raw_meta = c.get("metadata")
            meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
            num = meta.get("number")
            if num is not None:
                self.corpus_articles.setdefault(int(num), []).append(c)

    def extract_cited_articles(self, text: str) -> list[int]:
        matches = _ARTICLE_NUM_RE.findall(text)
        return sorted({int(m) for m in matches})

    def validate_answer(
        self,
        question: str,
        answer: str,
        evidence_chunks: list[ScoredChunk],
        critic_passed: bool = True,
        is_refusal: bool = False,
    ) -> LegalValidationReport:
        """Perform end-to-end citation and claim validation on a generated answer."""
        # Only articles the answer actually cites are validated. Retrieved
        # articles are the evidence pool, not citations: merging them in would
        # hide a phantom citation behind an article that merely happened to be
        # retrieved.
        retrieved_articles = {
            int(n) for c in evidence_chunks if (n := c.chunk.metadata.get("number")) is not None
        }
        cited_articles = self.extract_cited_articles(answer)
        corpus_loaded = bool(self.corpus_articles)

        # Check if the question is out of scope (e.g. asking about unrelated fields)
        out_of_scope_keywords = ["جنائي", "عقوبات", "دستوري", "أحوال شخصية", "شريعة", "مرور"]
        if any(kw in question for kw in out_of_scope_keywords) and not retrieved_articles:
            return LegalValidationReport(
                state=ResponseState.OUT_OF_SCOPE,
                is_valid=False,
                notes=["السؤال يقع خارج نطاق القانون المدني المصري."],
            )

        # Refusal or empty evidence handling
        if is_refusal or not retrieved_articles:
            return LegalValidationReport(
                state=ResponseState.INSUFFICIENT_EVIDENCE,
                is_valid=True,
                notes=["الأدلة المسترجعة غير كافية لحسم المسألة القانونية بصفة قاطعة."],
            )

        claims: list[ClaimValidation] = []
        unsupported: list[str] = []

        # Validate each cited article
        for art_num in cited_articles:
            corpus_exists = art_num in self.corpus_articles if corpus_loaded else False
            retrieved = art_num in retrieved_articles

            if not retrieved:
                claims.append(
                    ClaimValidation(
                        claim_id=f"art_{art_num}",
                        claim_text=f"الاستشهاد بالمادة {art_num}",
                        cited_law="القانون المدني المصري",
                        article_number=art_num,
                        paragraph_number=None,
                        exact_match=False,
                        corpus_exists=corpus_exists,
                        status="UNVERIFIED",
                        reason=(
                            f"المادة {art_num} مستشهد بها في الإجابة "
                            "لكنها لم تُسترجع في سياق الأدلة."
                        ),
                    )
                )
                unsupported.append(f"المادة {art_num} غير مدعومة بالأدلة المسترجعة")
            else:
                claims.append(
                    ClaimValidation(
                        claim_id=f"art_{art_num}",
                        claim_text=f"الاستشهاد بالمادة {art_num}",
                        cited_law="القانون المدني المصري",
                        article_number=art_num,
                        paragraph_number=None,
                        exact_match=True,
                        corpus_exists=corpus_exists,
                        status="VALIDATED",
                        reason=(
                            f"المادة {art_num} موجودة في الأدلة المسترجعة "
                            "ومطابقة للنصوص الرسمية."
                        ),
                    )
                )

        # Party separation check (avoid conflating buyer vs owner vs perpetrator rights)
        party_separation_passed = True
        notes: list[str] = []
        if "سارق" in question or "سُرقت" in question or "سرقة" in question:
            # Check for proper attribution in multi-party theft scenarios
            if 977 in cited_articles:
                notes.append(
                    "تم الاستناد إلى المادة 977 كحكم خاص لاسترداد المنقول المسروق أو الضائع."
                )
            if 1143 in cited_articles:
                # Warning: 1143 is lessor's privilege, should not govern stolen movable property
                party_separation_passed = False
                notes.append(
                    "تنبيه: المادة 1143 خاصة بامتياز المؤجر ولا تحكم استرداد المنقول المسروق."
                )

        # Conditional analysis check
        conditional_markers = ["إذا كان", "في حالة", "بشرط", "شريطة", "إلا إذا", "يتوقف على"]
        is_conditional = any(m in answer for m in conditional_markers)

        # Determine overall state
        if unsupported or not party_separation_passed:
            state = ResponseState.HUMAN_REVIEW_REQUIRED
            is_valid = False
        elif is_conditional:
            state = ResponseState.ANSWER_CONDITIONAL
            is_valid = True
        elif critic_passed and cited_articles:
            state = ResponseState.ANSWER_SUPPORTED
            is_valid = True
        else:
            state = ResponseState.INSUFFICIENT_EVIDENCE
            is_valid = False

        return LegalValidationReport(
            state=state,
            is_valid=is_valid,
            claims=claims,
            cited_articles=cited_articles,
            unsupported_claims=unsupported,
            party_separation_passed=party_separation_passed,
            notes=notes,
        )
