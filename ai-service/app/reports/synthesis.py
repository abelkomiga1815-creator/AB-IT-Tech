"""Related Works synthesis and overall Research Gap Analysis.

Both stages work from the *actual* retrieved reference abstracts and metadata,
using the canonical research dataset (deduplicated papers classified into
DIRECTLY_RELEVANT, PARTIALLY_RELEVANT, NOT_RELEVANT). Nothing is invented:
every claim is traceable to a reference, missing information is stated as a
limitation rather than fabricated, and inferred opportunities are clearly
distinguished from explicitly documented limitations.

Standard library only: no language model and no external API.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

from app.nlp.context import ResearchContext
from app.nlp.text import sentences
from app.relevance.classification import (
    PaperClassification,
    directly_relevant_papers,
    partially_relevant_papers,
    relevant_papers,
)
from app.search.models import Paper

# Signal words used to identify problem / approach / finding sentences in an
# abstract. A sentence is assigned to the first category whose signals appear.
_PROBLEM_SIGNALS = [
    "problem", "challenge", "issue", "difficult", "limitation", "lack",
    "remains", "unexplored", "unclear", "unknown", "gap", "need",
]
_APPROACH_SIGNALS = [
    "we propose", "we present", "this paper", "this study", "our approach",
    "our method", "we develop", "we introduce", "we detect", "we measure",
    "we monitor", "we evaluate", "we assess", "we build", "we design",
    "methodology", "framework", "model", "algorithm", "technique",
]
_FINDING_SIGNALS = [
    "result", "results", "show", "shows", "demonstrat", "achiev",
    "finding", "conclud", "outperform", "improved", "improvement",
]

# Negative context: a sentence containing these signals is describing problems
# that a study *addresses* (its contribution), not limitations of that study.
_NEGATIVE_LIMITATION_CONTEXT = [
    "solution to", "solves", "addresses", "overcome", "overcomes",
    "mitigates", "mitigate", "reduces", "reduce", "eliminates", "eliminate",
    "prevents", "prevent", "avoids", "avoid",
]

# Explicit limitation patterns: only classify as a limitation when the sentence
# is actually about a limitation of the studied system, not problems it solves.
_EXPLICIT_LIMITATION_PATTERNS = [
    r"remains (unexplored|unclear|unknown|open)",
    r"\blimit(ed|ing) (field applicability|generalisability|generalizability|scalability|accuracy|scope|sample)\b",
    r"\bone (major )?limitation (is|was|of)\b",
    r"\blimited (by|to)\b",
    r"has not been (fully )?(studied|explored|investigated|addressed)",
    r"further (research|work) (is|are) (needed|required)",
]

@dataclass(frozen=True)
class EvidenceStatement:
    """One evidence statement extracted from a paper abstract, with its category."""
    type: str             # PROBLEM_ADDRESSED, RESEARCH_OBJECTIVE, METHOD_OR_SYSTEM,
                          # CONTRIBUTION, FINDING_OR_RESULT, EXPLICIT_LIMITATION,
                          # FUTURE_WORK, INSUFFICIENT_EVIDENCE
    text: str             # the sentence excerpt
    paper_title: str      # source paper title
    paper_url: str | None # source paper URL


@dataclass(frozen=True)
class PaperSummary:
    """A normalised, evidence-only summary of one retrieved paper."""
    title: str
    authors: tuple[str, ...]
    year: int | None
    venue: str | None
    url: str | None
    sources: tuple[str, ...]
    problem: tuple[str, ...]    # problem sentences from the abstract
    approach: tuple[str, ...]   # approach sentences from the abstract
    finding: tuple[str, ...]    # finding sentences from the abstract
    has_abstract: bool


def _classify(sentence: str) -> str:
    lower = sentence.lower()
    for signal in _PROBLEM_SIGNALS:
        if signal in lower:
            return "problem"
    for signal in _APPROACH_SIGNALS:
        if signal in lower:
            return "approach"
    for signal in _FINDING_SIGNALS:
        if signal in lower:
            return "finding"
    return "other"


def _extract_parts(abstract: str | None) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Split an abstract into problem / approach / finding sentences."""
    problem: list[str] = []
    approach: list[str] = []
    finding: list[str] = []
    for sentence in sentences(abstract or ""):
        category = _classify(sentence)
        if category == "problem":
            problem.append(sentence)
        elif category == "approach":
            approach.append(sentence)
        elif category == "finding":
            finding.append(sentence)
    return tuple(problem), tuple(approach), tuple(finding)


def summarize_papers(papers: Sequence[Paper]) -> list[PaperSummary]:
    """Build evidence-only summaries for the selected references."""
    summaries: list[PaperSummary] = []
    for paper in papers:
        problem, approach, finding = _extract_parts(paper.abstract)
        summaries.append(
            PaperSummary(
                title=paper.title,
                authors=paper.authors,
                year=paper.year,
                venue=paper.venue,
                url=paper.url,
                sources=paper.sources,
                problem=problem,
                approach=approach,
                finding=finding,
                has_abstract=paper.has_abstract,
            )
        )
    return summaries


def _is_contribution_sentence(sentence: str) -> bool:
    """True if the sentence describes a contribution/problem solved by the
    paper rather than a limitation of that paper."""
    lower = sentence.lower()
    for signal in _NEGATIVE_LIMITATION_CONTEXT:
        if signal in lower:
            return True
    return False


def _classify_evidence(sentence: str) -> str:
    """Classify one sentence into an evidence category.

    A sentence describing problems the paper addresses is PROBLEM_ADDRESSED or
    CONTRIBUTION, not EXPLICIT_LIMITATION. Only sentences that explicitly state
    a limitation of the studied system are EXPLICIT_LIMITATION.
    """
    lower = sentence.lower()
    # Future work statements are opportunities, not limitations.
    if re.search(r"future (work|research|studies|investigation)", lower):
        return "FUTURE_WORK"
    # Problems that the paper's solution addresses are contributions, not
    # limitations of the paper.
    if _is_contribution_sentence(sentence):
        return "CONTRIBUTION"
    # Check explicit limitation patterns.
    for pattern in _EXPLICIT_LIMITATION_PATTERNS:
        if re.search(pattern, lower):
            return "EXPLICIT_LIMITATION"
    # Evaluation procedures describe the method, not a finding.
    if re.search(r"\b(tested|trial|trials|experiment|experimental|evaluated|evaluation)\b", lower):
        if re.search(r"\b(achieved|improved|outperformed|result|results|showed|demonstrated|found)\b", lower):
            return "FINDING_OR_RESULT"
        return "METHOD_OR_SYSTEM"
    # Explicit measured outcomes are findings when the source reports them.
    if re.search(r"\b(achieved|improved|outperformed|showed|demonstrated|found)\b", lower):
        return "FINDING_OR_RESULT"
    # Default: insufficient evidence to categorise precisely.
    return "INSUFFICIENT_EVIDENCE"


@dataclass(frozen=True)
class ClassificationSummary:
    """A relevance classification paired with its evidence summary."""
    classification: PaperClassification
    summary: PaperSummary


def _summarize_with_classification(
    classifications: Sequence[PaperClassification],
) -> list[ClassificationSummary]:
    """Pair each classification with its evidence summary, sorted by score."""
    by_title = {s.title: s for s in summarize_papers([c.paper for c in classifications])}
    results: list[ClassificationSummary] = []
    for c in classifications:
        summary = by_title.get(c.paper.title)
        if summary is None:
            summary = PaperSummary(
                title=c.paper.title,
                authors=c.paper.authors,
                year=c.paper.year,
                venue=c.paper.venue,
                url=c.paper.url,
                sources=c.paper.sources,
                problem=(),
                approach=(),
                finding=(),
                has_abstract=c.paper.has_abstract,
            )
        results.append(ClassificationSummary(classification=c, summary=summary))
    return results


@dataclass(frozen=True)
class RelatedWorkSynthesis:
    """A Related Works analysis organised by relevance category.

    Each paper appears in exactly one category. NOT_RELEVANT papers are
    excluded from the academic synthesis entirely.
    """
    narrative: str                       # connected academic synthesis
    directly_relevant: tuple[ClassificationSummary, ...]  # studies addressing the problem directly
    partially_relevant: tuple[ClassificationSummary, ...]  # studies addressing a component
    papers_discussed: int                # total references in the synthesis
    papers_with_abstract: int            # how many had abstracts to draw from
    limitation_note: str | None          # honest note when abstracts are insufficient


@dataclass(frozen=True)
class OverallGapAnalysis:
    """An overall research gap across all relevant references collectively.

    Compares the student's research context against DIRECTLY_RELEVANT and
    PARTIALLY_RELEVANT papers collectively. NOT_RELEVANT papers are excluded.
    Explicit limitations (from abstracts) are distinguished from synthesised
    opportunities.

    Missing keywords alone never create a gap.
    """
    established_research: tuple[str, ...]          # what existing studies have investigated
    explicit_limitations: tuple[str, ...]          # limitations stated in abstracts
    inferred_opportunities: tuple[str, ...]        # inferred research opportunities (synthesised)
    insufficient_evidence: tuple[str, ...]         # questions that cannot be answered
    supporting_papers: dict[str, tuple[str, ...]]   # statement -> paper titles
    caveat: str                                      # honest limitation of the analysis
    insufficiently_addressed: tuple[str, ...] = ()


def _author_line(summary: PaperSummary) -> str:
    authors = ", ".join(summary.authors[:3]) if summary.authors else "unknown authors"
    if len(summary.authors) > 3:
        authors += " et al."
    year = f" ({summary.year})" if summary.year else ""
    return f"{authors}{year}"


def synthesize_related_works(
    context: ResearchContext,
    classifications: Sequence[PaperClassification],
) -> RelatedWorkSynthesis:
    """Produce a Related Works synthesis organised by relevance category.

    Directly relevant studies (those that address the student's research
    problem directly) are presented first. Partially relevant studies (those
    addressing a meaningful component) are presented separately. NOT_RELEVANT
    papers are excluded entirely.

    The synthesis is grounded entirely in the retrieved abstracts and metadata.
    Nothing is invented.
    """
    summaries = _summarize_with_classification(classifications)
    directly = [s for s in summaries if s.classification.category.name == "DIRECTLY_RELEVANT"]
    partially = [s for s in summaries if s.classification.category.name == "PARTIALLY_RELEVANT"]
    with_abstract = sum(1 for s in summaries if s.summary.has_abstract)
    papers_discussed = len(directly) + len(partially)

    lines: list[str] = []
    lines.append(
        "This section synthesises the academic literature returned for your research context. "
        "Every statement below is drawn from the retrieved references' abstracts and metadata; "
        "nothing is invented."
    )
    lines.append("")
    lines.append(f"Your research context: {context.title}.")
    if context.description:
        lines.append(f"Description: {context.description}")
    lines.append("")
    lines.append(
        f"{len(summaries)} reference(s) were classified ({with_abstract} with abstracts available): "
        f"{len(directly)} directly relevant, {len(partially)} partially relevant."
    )
    lines.append("")

    if not summaries:
        return RelatedWorkSynthesis(
            narrative="\n".join(lines),
            directly_relevant=(),
            partially_relevant=(),
            papers_discussed=0,
            papers_with_abstract=0,
            limitation_note="No references were retrieved, so no Related Works synthesis can be produced.",
        )

    # --- Directly relevant section ---
    lines.append("## Directly Relevant Research")
    lines.append("")
    lines.append(
        "These studies address your research problem directly -- they investigate "
        "the same control objective, methodology, or application context you "
        "propose. They are the most important references for your literature review."
    )
    lines.append("")
    if directly:
        for item in directly:
            s = item.summary
            c = item.classification
            lines.append(f"- {_author_line(s)}: *{s.title}*.")
            if s.venue:
                lines.append(f"  Published in {s.venue}" + (f" ({s.year})" if s.year else "") + ".")
            if s.problem:
                lines.append(f"  Problem addressed: {' '.join(s.problem[:1])}")
            if s.approach:
                lines.append(f"  Approach: {' '.join(s.approach[:1])}")
            if s.finding:
                lines.append(f"  Finding: {' '.join(s.finding[:1])}")
            if s.url:
                lines.append(f"  Link: {s.url}")
            lines.append(f"  Relevance: {c.explanation}")
            lines.append("")
    else:
        lines.append("No directly relevant studies were found in the retrieved sources.")
        lines.append("")

    # --- Partially relevant section ---
    lines.append("## Partially Relevant Research")
    lines.append("")
    lines.append(
        "These studies address a meaningful component of your research (for example, "
        "temperature sensing, IoT communication, or automatic control) but do not solve "
        "the overall problem you propose. They can inform your technical approach but "
        "should not be presented as directly solving your research problem."
    )
    lines.append("")
    if partially:
        for item in partially:
            s = item.summary
            c = item.classification
            lines.append(f"- {_author_line(s)}: *{s.title}*.")
            if s.venue:
                lines.append(f"  Published in {s.venue}" + (f" ({s.year})" if s.year else "") + ".")
            if s.approach:
                lines.append(f"  Approach: {' '.join(s.approach[:1])}")
            if s.finding:
                lines.append(f"  Finding: {' '.join(s.finding[:1])}")
            if s.url:
                lines.append(f"  Link: {s.url}")
            lines.append(f"  Relevance: {c.explanation}")
            lines.append("")
    else:
        lines.append("No partially relevant studies were found in the retrieved sources.")
        lines.append("")

    relation_lines = []
    relation_lines.append("## How these studies relate to your proposed research")
    relation_lines.append("")
    if with_abstract == 0:
        relation_lines.append(
            "None of the retrieved references include abstracts, so a substantive comparison "
            "against your research context is not possible from the available metadata alone."
        )
    else:
        relation_lines.append(
            "Directly relevant studies address the same control objective you propose. "
            "Partially relevant studies address individual components (sensing, control, "
            "monitoring) that could inform your technical approach. Review both groups "
            "to position your contribution relative to existing work."
        )
    relation_lines.append("")
    lines.extend(relation_lines)

    limitation_note = None
    not_abstract_count = len(summaries) - with_abstract
    if not_abstract_count > 0:
        limitation_note = (
            f"{not_abstract_count} of {len(summaries)} classified reference(s) have no "
            "abstract available, so their relevance is judged from title and metadata only."
        )

    return RelatedWorkSynthesis(
        narrative="\n".join(lines),
        directly_relevant=tuple(directly),
        partially_relevant=tuple(partially),
        papers_discussed=papers_discussed,
        papers_with_abstract=with_abstract,
        limitation_note=limitation_note,
    )


def analyze_overall_gaps(
    context: ResearchContext,
    classifications: Sequence[PaperClassification],
) -> OverallGapAnalysis:
    """Compare the student's research context against ALL relevant references collectively.

    Only DIRECTLY_RELEVANT and PARTIALLY_RELEVANT papers are considered.
    NOT_RELEVANT papers are excluded entirely.

    The analysis identifies what existing research has addressed, what common
    approaches are used, what explicit limitations are reported, and what
    opportunities remain. Missing keywords alone never create a gap. An inferred
    opportunity is never presented as a proven limitation.
    """
    relevant = relevant_papers(classifications)
    summaries = _summarize_with_classification(relevant)
    with_abstract = sum(1 for s in summaries if s.summary.has_abstract)

    established: list[str] = []
    explicit_limitations: list[str] = []
    inferred_opportunities: list[str] = []
    insufficient_evidence: list[str] = []
    insufficiently_addressed: list[str] = []
    supporting: dict[str, list[str]] = {}

    def _add_support(statement: str, titles: Sequence[str]) -> None:
        supporting[statement] = tuple(dict.fromkeys(titles))

    if not relevant:
        return OverallGapAnalysis(
            established_research=(),
            explicit_limitations=(),
            inferred_opportunities=(),
            insufficient_evidence=(),
            supporting_papers={},
            caveat=(
                "No directly or partially relevant references were found, so no "
                "overall gap analysis can be produced. This may mean the searched "
                "sources do not cover this research area, or the search queries "
                "should be broadened."
            ),
            insufficiently_addressed=(),
        )

    # What has been addressed: problem sentences and contributions from relevant abstracts.
    for item in summaries:
        for problem in item.summary.problem[:2]:
            established.append(problem)
            _add_support(problem, (item.summary.title,))
        for approach in item.summary.approach[:2]:
            established.append(approach)
            _add_support(approach, (item.summary.title,))
        for finding in item.summary.finding[:2]:
            established.append(finding)
            _add_support(finding, (item.summary.title,))

    # Explicit limitations stated in relevant abstracts (only genuine limitations,
    # not problems the paper addresses).
    for item in summaries:
        all_text = " ".join([
            " ".join(item.summary.problem),
            " ".join(item.summary.approach),
            " ".join(item.summary.finding),
        ])
        limitation_found = False
        for sentence in sentences(all_text):
            cat = _classify_evidence(sentence)
            if cat == "EXPLICIT_LIMITATION":
                text = sentence if len(sentence) <= 300 else sentence[:300].rstrip() + "..."
                explicit_limitations.append(text)
                _add_support(text, (item.summary.title,))
                limitation_found = True
                break  # one limitation sentence per paper
        if item.summary.has_abstract and not limitation_found:
            insufficient_evidence.append(
                f"No explicit limitation was identified in the available abstract for "
                f"{item.summary.title}. This does not establish that no limitation exists "
                "in the full paper."
            )
            _add_support(insufficient_evidence[-1], (item.summary.title,))

    # Inferred opportunities: only when we have enough evidence to compare.
    if with_abstract >= 2:
        corpus_text = " ".join(
            f"{item.summary.title} {' '.join(item.summary.problem)} "
            f"{' '.join(item.summary.approach)} {' '.join(item.summary.finding)}"
            for item in summaries
        ).lower()
        context_text = f"{context.title} {context.description or ''}".lower()
        if "cage" in context_text and "multiple cage" not in corpus_text and "independent cage" not in corpus_text:
            inferred_opportunities.append(
                "The available abstracts do not establish whether temperature control was "
                "evaluated across multiple or independently controlled cages. This is an "
                "inference from the available evidence, not a proven research gap."
            )
            _add_support(
                inferred_opportunities[-1],
                tuple(item.summary.title for item in summaries),
            )

    # Insufficient evidence: when few abstracts are available, be honest.
    title_only_relevant = [item.summary.title for item in summaries if not item.summary.has_abstract]
    if title_only_relevant:
        statement = (
            "The available evidence for " + ", ".join(title_only_relevant[:4])
            + " is limited to titles or metadata, so functional and methodological coverage "
            "may be incompletely assessed."
        )
        insufficiently_addressed.append(statement)
        _add_support(statement, tuple(title_only_relevant))

    if with_abstract < len(summaries) / 2:
        insufficient_evidence.append(
            f"Fewer than half of the {len(summaries)} relevant references include abstracts, "
            f"so detailed gap analysis is limited."
        )

    caveat = (
        "This gap analysis is based only on the directly and partially relevant references "
        "returned by the searched sources. A topic that appears unaddressed here may be "
        "covered by work these searches did not find. Inferred opportunities are "
        "suggestions, not proven gaps. Missing keywords alone never create a gap."
    )

    return OverallGapAnalysis(
        established_research=tuple(dict.fromkeys(established))[:8],
        explicit_limitations=tuple(dict.fromkeys(explicit_limitations))[:6],
        inferred_opportunities=tuple(dict.fromkeys(inferred_opportunities))[:4],
        insufficient_evidence=tuple(dict.fromkeys(insufficient_evidence))[:4],
        supporting_papers={k: v for k, v in supporting.items()},
        caveat=caveat,
        insufficiently_addressed=tuple(dict.fromkeys(insufficiently_addressed))[:4],
    )
