from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.nlp.context import ResearchContext
from app.relevance.classification import PaperClassification, RelevanceCategory


@dataclass(frozen=True)
class NoveltyDimension:
    dimension: str
    assessment: str
    evidence: tuple[str, ...]
    uncertainty: str


@dataclass(frozen=True)
class NoveltyAssessment:
    conclusion: str
    dimensions: tuple[NoveltyDimension, ...]
    evidence_status: str
    caveat: str
    is_numerical_score: bool = False


def assess_novelty(
    context: ResearchContext,
    classifications: Sequence[PaperClassification],
) -> NoveltyAssessment:
    direct = [c for c in classifications if c.category == RelevanceCategory.DIRECTLY_RELEVANT]
    partial = [c for c in classifications if c.category == RelevanceCategory.PARTIALLY_RELEVANT]
    if not direct and not partial:
        dimensions = (
            NoveltyDimension("problem_novelty", "Potential differentiation cannot be established.",
                             (), "No directly or partially relevant retrieved literature was available."),
            NoveltyDimension("functional_novelty", "Insufficient evidence.",
                             (), "Existing system functionality could not be reviewed."),
            NoveltyDimension("methodological_novelty", "Insufficient evidence.",
                             (), "No relevant methods were retrieved."),
            NoveltyDimension("contextual_novelty", "Potentially differentiated context remains unverified.",
                             (), "No comparable target environment was retrieved."),
            NoveltyDimension("integration_novelty", "Insufficient evidence.",
                             (), "No relevant combinations of technologies were reviewed."),
            NoveltyDimension("evaluation_novelty", "Insufficient evidence.",
                             (), "No relevant validation settings or performance measures were retrieved."),
        )
        return NoveltyAssessment(
            conclusion="No reliable novelty conclusion can be made from the available retrieved literature.",
            dimensions=dimensions,
            evidence_status="insufficient",
            caveat="A limited search cannot prove that the problem or functionality has never been researched.",
        )

    evidence = tuple(c.paper.title for c in (direct + partial)[:8])
    direct_titles = tuple(c.paper.title for c in direct[:6])
    partial_titles = tuple(c.paper.title for c in partial[:6])
    dimensions = (
        NoveltyDimension(
            "problem_novelty",
            "Existing work appears to address closely related problems." if direct else "Existing work provides only partial problem coverage.",
            direct_titles or partial_titles,
            "Target-problem differences remain to be verified in full text." if direct else "Available abstracts do not establish complete problem coverage.",
        ),
        NoveltyDimension(
            "functional_novelty",
            "Potentially differentiated functionality requires comparison of demonstrated system behavior."
            if partial or direct else "Insufficient evidence.",
            direct_titles or partial_titles,
            "Do not infer missing functionality without full-text evidence.",
        ),
        NoveltyDimension(
            "methodological_novelty",
            "A meaningful method combination may be differentiated only if it differs from retrieved approaches.",
            evidence,
            "The retrieved abstracts do not by themselves establish all methodological differences.",
        ),
        NoveltyDimension(
            "contextual_novelty",
            "Application to the proposed environment may provide contextual differentiation.",
            partial_titles or direct_titles,
            "Environmental and population differences must be supported by evidence.",
        ),
        NoveltyDimension(
            "integration_novelty",
            "Integration novelty depends on whether the proposed combination is demonstrated by the reviewed studies.",
            evidence,
            "No conclusion should be made solely from overlapping technologies.",
        ),
        NoveltyDimension(
            "evaluation_novelty",
            "Evaluation novelty remains a potential opportunity unless comparable validation is established.",
            evidence,
            "Operating conditions and performance measures require further source review.",
        ),
    )
    conclusion = (
        "The proposed project may contain potentially differentiated aspects, but substantial "
        "similar existing work was retrieved."
        if direct
        else "The retrieved literature provides partial support only; potentially differentiated aspects remain to be verified."
    )
    return NoveltyAssessment(
        conclusion=conclusion,
        dimensions=dimensions,
        evidence_status="limited" if not direct else "comparative",
        caveat="This is a qualitative evidence comparison, not proof of absolute novelty or originality.",
    )
