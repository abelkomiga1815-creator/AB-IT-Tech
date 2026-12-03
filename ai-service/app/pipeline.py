"""The research pipeline: context -> search -> canonical dataset -> analysis.

The research title and description are understood together as one coherent
:class:`ResearchContext`. That context drives search-query generation. Retrieved
papers are deduplicated into a *canonical research dataset*, then each paper is
classified into exactly one of three relevance categories
(:class:`~app.relevance.classification.RelevanceCategory`). All report sections
-- similarity, related works, gap analysis -- derive from this single canonical
dataset so counts and paper selections never contradict each other.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from app.gap_analysis.analyzer import GapAnalysis, analyze_gaps
from app.nlp.context import ResearchContext, build_context
from app.nlp.keywords import Keyword, build_search_queries, extract_keywords
from app.recommendations.terms import RelatedTerm, related_terms
from app.recommendations.titles import TitleSuggestion, suggest_titles
from app.relevance.classification import (
    PaperClassification,
    classify_papers,
    directly_relevant_papers,
    not_relevant_papers,
    partially_relevant_papers,
    relevant_papers,
)
from app.reports.synthesis import OverallGapAnalysis, RelatedWorkSynthesis, analyze_overall_gaps, synthesize_related_works
from app.novelty.assessment import NoveltyAssessment, assess_novelty
from app.search.models import SearchOutcome
from app.search.service import SearchService
from app.similarity.indicator import ScoredPaper, SimilarityIndicator, compute_similarity, score_papers
from app.similarity.relevance import RelevanceJudgment, build_profile, judge_relevance


@dataclass(frozen=True)
class AnalysisResult:
    title: str
    abstract: str | None
    context: ResearchContext
    keywords: list[Keyword]
    queries: list[str]
    outcome: SearchOutcome
    ranked_papers: list[ScoredPaper]
    relevance_judgments: list[RelevanceJudgment]
    classifications: list[PaperClassification]
    directly_relevant_papers: list[PaperClassification]
    partially_relevant_papers: list[PaperClassification]
    not_relevant_papers: list[PaperClassification]
    similarity: SimilarityIndicator
    gaps: GapAnalysis
    synthesis: RelatedWorkSynthesis
    overall_gaps: OverallGapAnalysis
    novelty: NoveltyAssessment
    related_terms: list[RelatedTerm]
    titles: list[TitleSuggestion]
    generated_at: datetime


class ResearchPipeline:
    def __init__(self, search_service: SearchService, clock: Callable[[], datetime] | None = None):
        self._search = search_service
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def extract(title: str, abstract: str | None) -> tuple[list[Keyword], list[str]]:
        """Legacy keyword extraction used by the /keywords endpoint.

        Keywords come from title + description; queries are the simple
        keyword-based queries (no context expansion) to keep this endpoint
        lightweight and free of external calls.
        """
        keywords = extract_keywords(title, abstract or "")
        return keywords, build_search_queries(keywords)

    @staticmethod
    def build_context(title: str, abstract: str | None) -> ResearchContext:
        """Build the unified research context from title and description."""
        return build_context(title, abstract)

    async def analyze(self, title: str, abstract: str | None, max_results: int) -> AnalysisResult:
        # Stage 1: unified research context (title + description together).
        context = self.build_context(title, abstract)
        keywords = list(context.keywords)

        # Stage 2: aspect-based search queries from the unified context.
        queries = build_search_queries(context, max_queries=5)
        project_text = context.combined_text

        # Stage 3: retrieve candidates from all configured providers.
        outcome = await self._search.search(queries, max_results)

        # Stage 4: deduplicate into ONE canonical research dataset.
        # All report sections derive from this deduplicated list so counts
        # never contradict each other.
        canonical_papers = outcome.papers

        # Stage 5: TF-IDF similarity scores for every canonical paper.
        ranked = score_papers(project_text, canonical_papers)

        # Stage 6: three-category relevance classification of every canonical
        # paper, driven by the unified context (title + description).
        profile = build_profile(title, abstract)
        judgments = [judge_relevance(item.paper, profile) for item in ranked]
        classifications = classify_papers(canonical_papers, context)

        directly_relevant = directly_relevant_papers(classifications)
        partially_relevant = partially_relevant_papers(classifications)
        not_relevant = not_relevant_papers(classifications)
        all_relevant = relevant_papers(classifications)

        now = self._clock()

        # Stage 7: similarity is computed over the canonical dataset. The
        # aggregate score reflects papers with abstracts only (title-only
        # matches never determine the overall level).
        similarity = compute_similarity(title, abstract, ranked, len(all_relevant))

        # Stage 8: gap analysis over the canonical dataset (all papers, since
        # gaps describe what the retrieved literature collectively does not
        # cover).
        gaps = analyze_gaps(keywords, canonical_papers, current_year=now.year)

        # Stage 9: Related Works synthesis and Overall Gap Analysis use only
        # directly + partially relevant papers. NOT_RELEVANT papers are
        # excluded from academic conclusions.
        synthesis = synthesize_related_works(context, all_relevant)
        overall_gaps = analyze_overall_gaps(context, all_relevant)
        novelty = assess_novelty(context, all_relevant)

        return AnalysisResult(
            title=title,
            abstract=abstract,
            context=context,
            keywords=keywords,
            queries=queries,
            outcome=outcome,
            ranked_papers=ranked,
            relevance_judgments=judgments,
            classifications=classifications,
            directly_relevant_papers=directly_relevant,
            partially_relevant_papers=partially_relevant,
            not_relevant_papers=not_relevant,
            similarity=similarity,
            gaps=gaps,
            synthesis=synthesis,
            overall_gaps=overall_gaps,
            novelty=novelty,
            related_terms=related_terms(project_text, [c.paper for c in all_relevant]),
            titles=suggest_titles(title, keywords, gaps),
            generated_at=now,
        )
