"""Builds the structured research report. Retrieved facts and the tool's own analysis are kept apart.

All report sections derive from a single canonical research dataset:
provider results → parsed papers → deduplicated → three-category relevance
classification. Counts and paper selections never contradict each other across
sections.
"""
from __future__ import annotations

from typing import Any

from app.core.serialization import to_api
from app.pipeline import AnalysisResult
from app.relevance.classification import (
    PaperClassification,
    directly_relevant_papers,
    not_relevant_papers,
    partially_relevant_papers,
    relevant_papers,
)
from app.search.models import ProviderStatus

MAX_RELATED_WORKS = 200

METHODOLOGY = [
    "Key terms were extracted from the project title and abstract with a statistical phrase-scoring method.",
    "Only those key terms (never the full text) were sent as search queries to the configured academic providers.",
    "The returned papers were de-duplicated by DOI and normalised title into one canonical research dataset.",
    "Each paper was classified into exactly one of three relevance categories: directly relevant, "
    "partially relevant, or not relevant, based on the project title and description together.",
    "Similarity measures lexical text overlap (TF-IDF cosine) and is reported separately from relevance.",
    "Related Works synthesis and Research Gap Analysis use only directly and partially relevant papers.",
    "Gap analysis compares the project context against relevant studies collectively; missing keywords alone never create a gap.",
    "Alternative titles are templates filled with your own key terms. No language model was used.",
]

_STATUS_TEXT = {
    ProviderStatus.OK: "answered",
    ProviderStatus.NO_RESULTS: "answered, no matching papers",
    ProviderStatus.RATE_LIMITED: "rate limited (results may be incomplete)",
    ProviderStatus.UNAVAILABLE: "unavailable (results may be incomplete)",
}


def _classification_entry(c: PaperClassification, tfidf_score: float) -> dict[str, Any]:
    """Serialise one classified paper for the report."""
    provenance = c.evidence_provenance
    transferability = c.technical_transferability
    return {
        **to_api(c.paper),
        "similarityScore": round(tfidf_score, 4),
        "relevanceCategory": c.category.value,
        "relevanceClassification": c.category.value,
        "relevanceScore": c.score,
        "contextScore": c.context_score,
        "relevanceExplanation": c.explanation,
        "evidenceTerms": list(c.evidence_terms),
        "basis": c.basis,
        "evidenceLevel": c.evidence_level,
        "evidenceProvenance": {
            "evidenceLevel": provenance.evidence_level,
            "sourceSection": provenance.source_section,
            "supportingText": provenance.supporting_text,
            "sourceIdentifier": provenance.source_identifier,
            "extractionStatus": provenance.extraction_status,
            "limitation": provenance.limitation,
        } if provenance else None,
        "technicalTransferability": {
            "applicable": transferability.applicable,
            "score": transferability.score,
            "explanation": transferability.explanation,
            "adaptationRequirements": transferability.adaptation_requirements,
            "limitations": transferability.limitations,
        } if transferability else None,
    }


def _flat_paper_entry(c: PaperClassification, tfidf_score: float) -> dict[str, Any]:
    """Flat paper entry for relatedWorksSynthesis (matches frontend type)."""
    provenance = c.evidence_provenance
    transferability = c.technical_transferability
    return {
        "title": c.paper.title,
        "authors": list(c.paper.authors),
        "year": c.paper.year,
        "venue": c.paper.venue,
        "url": c.paper.url,
        "sources": list(c.paper.sources),
        "citationCount": c.paper.citation_count,
        "similarityScore": round(tfidf_score, 4),
        "relevanceClassification": c.category.value,
        "relevanceScore": c.score,
        "contextScore": c.context_score,
        "matchConfidence": c.match_confidence,
        "evidenceTerms": list(c.evidence_terms),
        "relevanceExplanation": c.explanation,
        "basis": c.basis,
        "evidenceLevel": c.evidence_level,
        "evidenceProvenance": {
            "evidenceLevel": provenance.evidence_level,
            "sourceSection": provenance.source_section,
            "supportingText": provenance.supporting_text,
            "sourceIdentifier": provenance.source_identifier,
            "extractionStatus": provenance.extraction_status,
            "limitation": provenance.limitation,
        } if provenance else None,
        "technicalTransferability": {
            "applicable": transferability.applicable,
            "score": transferability.score,
            "explanation": transferability.explanation,
            "adaptationRequirements": transferability.adaptation_requirements,
            "limitations": transferability.limitations,
        } if transferability else None,
    }


def build_report(result: AnalysisResult) -> dict[str, Any]:
    outcome = result.outcome
    sources = to_api(outcome.providers)
    classifications = result.classifications

    # Canonical dataset counts -- every section uses these.
    canonical_papers = outcome.papers
    directly = directly_relevant_papers(classifications)
    partially = partially_relevant_papers(classifications)
    not_rel = not_relevant_papers(classifications)

    related_work = _related_work(result)

    synthesis = result.synthesis
    synthesis_data: dict[str, Any] = {
        "narrative": synthesis.narrative,
        "directlyRelevant": [],
        "partiallyRelevant": [],
        "papersDiscussed": synthesis.papers_discussed,
        "papersWithAbstract": synthesis.papers_with_abstract,
    }
    if synthesis.limitation_note:
        synthesis_data["limitationNote"] = synthesis.limitation_note
    for item in synthesis.directly_relevant:
        synthesis_data["directlyRelevant"].append(
            _flat_paper_entry(item.classification, _tfidf_score(result, item.classification.paper))
        )
    for item in synthesis.partially_relevant:
        synthesis_data["partiallyRelevant"].append(
            _flat_paper_entry(item.classification, _tfidf_score(result, item.classification.paper))
        )

    overall_gaps = result.overall_gaps
    gaps_data: dict[str, Any] = {
        "establishedResearch": list(overall_gaps.established_research),
        "explicitLimitations": list(overall_gaps.explicit_limitations),
        "inferredOpportunities": list(overall_gaps.inferred_opportunities),
        "insufficientEvidence": list(overall_gaps.insufficient_evidence),
        "insufficientlyAddressed": list(overall_gaps.insufficiently_addressed),
        "caveat": overall_gaps.caveat,
    }
    if overall_gaps.supporting_papers:
        gaps_data["supportingPapers"] = {
            k: list(v) for k, v in overall_gaps.supporting_papers.items()
        }

    # Audit trail: every classified paper with its category and explanation.
    audit_data: list[dict[str, Any]] = []
    for c in classifications:
        audit_data.append({
            "title": c.paper.title,
            "authors": list(c.paper.authors),
            "year": c.paper.year,
            "venue": c.paper.venue,
            "doi": c.paper.doi,
            "url": c.paper.url,
            "sources": list(c.paper.sources),
            "category": c.category.value,
            "score": c.score,
            "contextScore": c.context_score,
            "matchConfidence": c.match_confidence,
            "basis": c.basis,
            "explanation": c.explanation,
            "evidenceTerms": list(c.evidence_terms),
            "actualResearchObjective": c.actual_research_objective,
            "projectRequirement": c.project_requirement,
            "relationshipEvidence": c.relationship_evidence,
            "importantDifferences": c.important_differences,
            "evidenceLocation": c.evidence_location,
            "evidenceLevel": c.evidence_level,
            "evidenceProvenance": {
                "evidenceLevel": c.evidence_provenance.evidence_level,
                "sourceSection": c.evidence_provenance.source_section,
                "supportingText": c.evidence_provenance.supporting_text,
                "sourceIdentifier": c.evidence_provenance.source_identifier,
                "extractionStatus": c.evidence_provenance.extraction_status,
                "limitation": c.evidence_provenance.limitation,
            } if c.evidence_provenance else None,
            "technicalTransferability": {
                "applicable": c.technical_transferability.applicable,
                "score": c.technical_transferability.score,
                "explanation": c.technical_transferability.explanation,
                "adaptationRequirements": c.technical_transferability.adaptation_requirements,
                "limitations": c.technical_transferability.limitations,
            } if c.technical_transferability else None,
            "hasAbstract": c.paper.has_abstract,
            "evidenceSource": c.paper.evidence_source,
            "originalIdentifiers": list(c.paper.original_identifiers),
            "retrievalMetadata": list(c.paper.retrieval_metadata),
            "rejectionReason": c.explanation if c.category.value == "not_relevant" else None,
            "manualReviewRequired": c.category.value == "partially_relevant" and c.basis == "title_only",
        })

    insufficient = [
        c for c in classifications
        if c.category.value == "not_relevant" and c.basis == "title_only"
        or c.basis == "title_only"
    ]
    raw_provider_results = outcome.raw_provider_records
    if raw_provider_results == 0:
        raw_provider_results = sum(report.papers_found for report in outcome.providers)
    parsed_records = outcome.parsed_records
    if parsed_records == 0:
        parsed_records = raw_provider_results

    return {
        "generatedAt": to_api(result.generated_at),
        "project": {"title": result.title, "hasAbstract": bool(result.abstract)},
        "retrieved": {
            "queries": result.queries,
            "sources": sources,
            "rawProviderResults": raw_provider_results,
            "parsedRecords": parsed_records,
            "uniquePapers": len(canonical_papers),
            "classifiedPapers": len(classifications),
            "papersWithAbstract": sum(1 for paper in canonical_papers if paper.has_abstract),
            "papersWithoutAbstract": sum(1 for paper in canonical_papers if not paper.has_abstract),
            "titleOnlyPapers": sum(1 for paper in canonical_papers if paper.evidence_level.value == "title_only"),
            "abstractAvailablePapers": sum(1 for paper in canonical_papers if paper.evidence_level.value == "abstract_available"),
            "fullTextAvailablePapers": sum(1 for paper in canonical_papers if paper.full_text_url and not paper.full_text_analyzed),
            "fullTextAnalyzedPapers": sum(1 for paper in canonical_papers if paper.full_text_analyzed),
            "directlyRelevant": len(directly),
            "partiallyRelevant": len(partially),
            "notRelevant": len(not_rel),
            "papersWithInsufficientEvidence": len(insufficient),
            "relatedWorksIncluded": len(related_work),
            "gapAnalysisPapers": len(relevant_papers(classifications)),
            "relatedWork": related_work,
            "audit": audit_data,
        },
        "analysis": {
            "keywords": to_api(result.keywords),
            "similarity": to_api(result.similarity),
            "gapAnalysis": to_api(result.overall_gaps),
            "relatedWorksSynthesis": synthesis_data,
            "overallGapAnalysis": gaps_data,
            "noveltyAssessment": {
                "conclusion": result.novelty.conclusion,
                "evidenceStatus": result.novelty.evidence_status,
                "caveat": result.novelty.caveat,
                "isNumericalScore": result.novelty.is_numerical_score,
                "dimensions": [
                    {
                        "dimension": item.dimension,
                        "assessment": item.assessment,
                        "evidence": list(item.evidence),
                        "uncertainty": item.uncertainty,
                    }
                    for item in result.novelty.dimensions
                ],
            },
            "relatedTerms": to_api(result.related_terms),
            "alternativeTitles": to_api(result.titles),
        },
        "methodology": METHODOLOGY,
        "notices": _notices(result, related_work, classifications),
    }


def _related_work(result: AnalysisResult) -> list[dict[str, Any]]:
    """Related works from directly + partially relevant papers only.

    Each paper appears exactly once, ordered by combined relevance score.
    NOT_RELEVANT papers are excluded entirely.
    """
    all_relevant = relevant_papers(result.classifications)
    related: list[dict[str, Any]] = []
    for classification in all_relevant[:MAX_RELATED_WORKS]:
        paper = classification.paper
        tfidf_score = _tfidf_score(result, paper)
        related.append(_classification_entry(classification, tfidf_score))
    return related


def _tfidf_score(result: AnalysisResult, paper) -> float:
    for item in result.ranked_papers:
        if item.paper.title == paper.title and item.paper.doi == paper.doi:
            return item.score
    return 0.0


def _notices(
    result: AnalysisResult,
    related: list[dict[str, Any]],
    classifications,
) -> list[str]:
    notices = [
        result.similarity.disclaimer,
        "Only papers returned by the sources searched were considered. Other relevant work may exist.",
    ]
    problems = [
        f"{report.provider} ({_STATUS_TEXT[report.status]})"
        for report in result.outcome.providers
        if report.status in (ProviderStatus.RATE_LIMITED, ProviderStatus.UNAVAILABLE)
    ]
    if problems:
        notices.append("Some sources had problems: " + ", ".join(problems) + ". Run the analysis again later for fuller results.")
    if result.outcome.papers and result.similarity.papers_with_abstract < len(result.outcome.papers):
        notices.append("Some papers had no abstract; those were compared by title only.")
    if result.outcome.papers and not related:
        notices.append("No retrieved paper was judged relevant to your project. Broadening your keywords "
                       "or searching again later may find more relevant work.")
    elif result.outcome.papers and len(related) < len(result.outcome.papers):
        notices.append(
            f"{len(related)} of {len(result.outcome.papers)} unique paper(s) are relevant to your project; "
            "the others were not relevant enough to include."
        )
    if classifications:
        not_rel_count = len(not_relevant_papers(classifications))
        if not_rel_count > 0:
            notices.append(
                f"{not_rel_count} retrieved paper(s) were classified as not relevant and excluded "
                "from Related Works and Gap Analysis."
            )
    return notices
