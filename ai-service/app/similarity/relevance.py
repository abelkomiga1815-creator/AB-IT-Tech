"""Multi-stage academic relevance evaluation.

The existing pipeline ranked papers with TF-IDF cosine similarity alone. That measures shared
vocabulary, not shared research meaning: a paper on "AI for medical imaging" shares "AI" and
"prediction" with "AI-based student performance prediction" without being related.

This module judges relevance from the project's own *content tokens* (the distinctive domain and
problem words extracted from the title and abstract). A candidate is relevant only when it
actually discusses those concepts. Sharing only generic technical vocabulary ("AI", "machine
learning", "prediction", "system") is never enough, no matter how many generic terms match.

Everything here is heuristic and standard-library only: no language model and no external API.
That keeps it maintainable and free of new paid dependencies. The TF-IDF score remains a
supporting signal; the relevance judgment decides inclusion.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.nlp.context import ResearchContext
from app.nlp.keywords import Keyword, extract_keywords
from app.nlp.text import content_tokens
from app.search.models import Paper

# Domain-agnostic technical and research vocabulary. Two papers sharing only these words are not
# evidence of a shared research problem; they are excluded from the project's distinctive content
# tokens so a single generic term can never make a candidate look relevant.
GENERIC_TERMS: frozenset[str] = frozenset({
    "ai", "artificial intelligence", "machine learning", "ml", "deep learning",
    "neural network", "neural networks", "algorithm", "algorithms",
    "system", "systems", "model", "models", "data", "dataset", "datasets",
    "prediction", "predict", "predicting", "forecast", "forecasting",
    "classification", "classify", "detection", "detect", "recognition",
    "approach", "approaches", "method", "methods", "technique", "techniques",
    "analysis", "analyze", "evaluation", "evaluate", "study", "studies",
    "research", "paper", "papers", "based", "using", "via", "framework",
    "frameworks", "tool", "tools", "application", "applications", "solution",
    "solutions", "design", "implementation", "performance", "result", "results",
    "accuracy", "accurate", "efficient", "effectiveness",
})

MAX_CONTENT_TERMS = 8

# Relevance categories.
HIGH = "high"
MEDIUM = "medium"
LOW = "low"
IRRELEVANT = "irrelevant"

# Calibrated thresholds. The inclusion threshold is MEDIUM; a paper must share the project's
# distinctive content terms, so generic vocabulary alone can never clear it.
HIGH_SCORE = 0.60
MEDIUM_SCORE = 0.40
LOW_SCORE = 0.25

RELEVANT_CATEGORIES = frozenset({HIGH, MEDIUM})


@dataclass(frozen=True)
class ProjectProfile:
    """A normalised picture of the student's research, extracted from title and abstract."""
    content_terms: tuple[str, ...]          # specific content terms (topic, domain, problem)
    content_tokens: frozenset[str]          # all hyphen-split content tokens (distinctive + generic)
    distinctive_tokens: frozenset[str]      # content tokens that are not generic vocabulary
    generic_content_tokens: frozenset[str]  # content tokens that are generic vocabulary
    title_tokens: frozenset[str]            # distinctive tokens from the project title
    generic_terms: tuple[str, ...]          # generic technical terms that appear in the project
    text: str                               # normalised title + abstract, used for token matching


@dataclass(frozen=True)
class RelevanceJudgment:
    paper: Paper
    score: float                            # 0..1
    category: str                           # high | medium | low | irrelevant
    explanation: str
    matched_content: tuple[str, ...]        # content terms at least partly present in the candidate
    matched_generic: tuple[str, ...]        # generic terms found in the candidate


def build_profile(title: str, abstract: str | None) -> ProjectProfile:
    """Stage 1: understand the research from its title and abstract.

    Keyword extraction supplies candidate terms. Multi-word phrases and content-rich single words
    become the project's content terms; generic technical vocabulary is tracked separately.
    Content tokens are split on hyphens so "ai-based" becomes "ai" and "based" before the generic
    filter removes them from the distinctive set.
    """
    title = title or ""
    abstract = abstract or ""
    keywords = extract_keywords(title, abstract)
    project_text = f"{title}. {abstract}" if abstract else title
    all_text_tokens = set(_split_tokens(content_tokens(project_text)))
    title_distinctive = _distinctive_words(title)

    content_terms: list[str] = []
    generic_terms: list[str] = []
    seen: set[str] = set()

    for keyword in keywords:
        term = keyword.term.strip()
        key = term.lower()
        if key in seen or not key:
            continue
        seen.add(key)
        is_phrase = len(key.split()) > 1
        if key in GENERIC_TERMS:
            generic_terms.append(term)
        elif is_phrase or _is_content_rich(key, all_text_tokens):
            content_terms.append(term)
        else:
            generic_terms.append(term)

    # Title phrases carry the central subject; promote them to content terms.
    for keyword in keywords:
        if keyword.in_title and len(keyword.term.split()) > 1:
            key = keyword.term.strip().lower()
            if key not in seen:
                seen.add(key)
                content_terms.insert(0, keyword.term.strip())

    content_terms = content_terms[:MAX_CONTENT_TERMS]

    all_content_tokens: set[str] = set()
    for term in content_terms:
        all_content_tokens.update(_content_word_tokens(term))

    distinctive = {t for t in all_content_tokens if t not in GENERIC_TERMS}
    generic_content = {t for t in all_content_tokens if t in GENERIC_TERMS}

    return ProjectProfile(
        content_terms=tuple(content_terms),
        content_tokens=frozenset(all_content_tokens),
        distinctive_tokens=frozenset(distinctive),
        generic_content_tokens=frozenset(generic_content),
        title_tokens=frozenset(title_distinctive),
        generic_terms=tuple(generic_terms),
        text=project_text,
    )


def _is_content_rich(term: str, text_tokens: set[str]) -> bool:
    tokens = tuple(_split_tokens(content_tokens(term)))
    return bool(tokens) and all(t in text_tokens for t in tokens)


def _split_tokens(tokens: Sequence[str]) -> list[str]:
    """Split hyphenated tokens into components so 'ai-based' becomes 'ai' and 'based'."""
    out: list[str] = []
    for token in tokens:
        out.extend(token.split("-"))
    return out


def _content_word_tokens(term: str) -> tuple[str, ...]:
    """All hyphen-split tokens of a term."""
    return tuple(_split_tokens(content_tokens(term)))


def _distinctive_tokens(term: str) -> tuple[str, ...]:
    """Content tokens of a term that are not generic technical vocabulary."""
    return tuple(t for t in _content_word_tokens(term) if t not in GENERIC_TERMS)


def _distinctive_words(text: str) -> set[str]:
    return {t for t in _split_tokens(content_tokens(text)) if t not in GENERIC_TERMS}


def _matches_any(term_tokens: tuple[str, ...], paper_tokens: set[str]) -> bool:
    return bool(term_tokens) and any(token in paper_tokens for token in term_tokens)


def _matches_all(term_tokens: tuple[str, ...], paper_tokens: set[str]) -> bool:
    return bool(term_tokens) and all(token in paper_tokens for token in term_tokens)


def _score_and_category(distinctive_coverage: float, title_overlap: bool,
                        generic_overlap_ratio: float, has_content_match: bool) -> tuple[float, str]:
    score = round(0.70 * distinctive_coverage + 0.20 * (1.0 if title_overlap else 0.0)
                  + 0.10 * generic_overlap_ratio, 4)
    if not has_content_match:
        # Generic vocabulary alone can never lift a candidate above the low band.
        score = min(score, LOW_SCORE - 0.01)
    if has_content_match and score >= HIGH_SCORE:
        category = HIGH
    elif has_content_match and score >= MEDIUM_SCORE:
        category = MEDIUM
    elif has_content_match and score >= LOW_SCORE:
        category = LOW
    else:
        category = IRRELEVANT
    return score, category


def _explanation(profile: ProjectProfile, paper: Paper,
                 matched_content: tuple[str, ...], matched_generic: tuple[str, ...],
                 distinctive_coverage: float) -> str:
    if not matched_content and not matched_generic:
        return ("Shares no meaningful terms with the project; there is not enough information to "
                "establish relevance.")
    if not matched_content:
        names = ", ".join(matched_generic[:4])
        return (f"Shares only general technical vocabulary ({names}); that is not evidence of a "
                f"shared research problem, so relevance is uncertain.")
    if (len(matched_content) == len(profile.content_terms) and distinctive_coverage >= HIGH_SCORE
            and _title_shares_content(paper, profile)):
        names = ", ".join(matched_content)
        return (f"Same research focus: it discusses the project's core concepts ({names}) and its "
                f"title reflects the topic.")
    if _title_shares_content(paper, profile):
        names = ", ".join(matched_content[:4])
        return (f"Covers the project's core concepts ({names}) in its title; a closely related study.")
    names = ", ".join(matched_content[:4])
    return (f"Discusses related concepts ({names}); the context or methodology may differ, so "
            f"verify the fit before citing it.")


def _title_shares_content(paper: Paper, profile: ProjectProfile) -> bool:
    return bool(profile.title_tokens and (profile.title_tokens & _distinctive_words(paper.title)))


def judge_relevance(paper: Paper, profile: ProjectProfile) -> RelevanceJudgment:
    """Stage 4: evaluate one candidate's relevance to the project.

    A paper must share at least one of the project's distinctive (non-generic) content tokens.
    Generic-term overlap alone keeps it in the low/irrelevant band.
    """
    paper_tokens = set(_split_tokens(content_tokens(paper.text)))

    matched_content = tuple(term for term in profile.content_terms
                            if _matches_any(_distinctive_tokens(term), paper_tokens))
    matched_generic = tuple(term for term in profile.generic_terms
                            if _matches_all(_content_word_tokens(term), paper_tokens))

    distinctive_overlap = profile.distinctive_tokens & paper_tokens
    distinctive_coverage = (len(distinctive_overlap) / len(profile.distinctive_tokens)
                            if profile.distinctive_tokens else 0.0)
    generic_overlap = profile.generic_content_tokens & paper_tokens
    generic_overlap_ratio = (len(generic_overlap) / len(profile.generic_content_tokens)
                             if profile.generic_content_tokens else 0.0)
    title_overlap = bool(_title_shares_content(paper, profile))
    has_content_match = bool(distinctive_overlap)

    score, category = _score_and_category(distinctive_coverage, title_overlap,
                                          generic_overlap_ratio, has_content_match)

    return RelevanceJudgment(
        paper=paper,
        score=score,
        category=category,
        explanation=_explanation(profile, paper, matched_content, matched_generic,
                                 distinctive_coverage),
        matched_content=matched_content,
        matched_generic=matched_generic,
    )


def is_relevant(judgment: RelevanceJudgment) -> bool:
    """True when the candidate clears the calibrated relevance threshold."""
    return judgment.category in RELEVANT_CATEGORIES


def judge_context_relevance(paper: Paper, context: ResearchContext) -> float:
    """Score 0..1 how well a paper addresses the unified research context.

    The description supplies the research problem, objectives, methodology and
    application context. A paper that discusses these aspects scores higher,
    even when its terminology differs from the title. Pure title-term overlap
    without any description match is not enough for a high context score.

    Returns 0.0 when the context carries no usable description terms.
    """
    paper_tokens = set(_split_tokens(content_tokens(paper.text)))

    def _term_matches(term: str) -> bool:
        term_tokens = _split_tokens(content_tokens(term))
        if not term_tokens:
            return False
        matches = sum(1 for tok in term_tokens if tok in paper_tokens)
        # Strict matching: every token of the term must appear in the paper.
        return matches == len(term_tokens)

    score = 0.0
    total_weight = 0.0

    # Problem terms: strongest signal - the actual research phenomenon.
    # For each original term, check if it matches directly or if any of
    # its synonym expansions match. This lets papers using different
    # terminology (e.g. "broiler chicks" vs "chick keeping") still match.
    def _term_matches_any(orig_terms: tuple[str, ...], exp_terms: tuple[str, ...]) -> float:
        if not orig_terms:
            return 0.0
        matched = 0
        for ot in orig_terms:
            ot_tokens = set(_split_tokens(content_tokens(ot)))
            if _term_matches(ot):
                matched += 1
                continue
            # Check if any expanded term that shares a token with the
            # original term also matches.
            for et in exp_terms:
                et_tokens = set(_split_tokens(content_tokens(et)))
                if ot_tokens & et_tokens and _term_matches(et):
                    matched += 1
                    break
        return matched / len(orig_terms)

    if context.problem_terms:
        weight = 0.40
        score += weight * _term_matches_any(context.problem_terms, context.expanded_problem_terms)
        total_weight += weight
    # Objective terms: what the research aims to achieve.
    if context.objective_terms:
        weight = 0.30
        score += weight * _term_matches_any(context.objective_terms, context.expanded_objective_terms)
        total_weight += weight
    # Method terms: how the research is carried out.
    if context.method_terms:
        weight = 0.20
        score += weight * _term_matches_any(context.method_terms, context.expanded_method_terms)
        total_weight += weight
    # Context terms: who/where the research applies.
    if context.context_terms:
        weight = 0.10
        score += weight * _term_matches_any(context.context_terms, context.expanded_context_terms)
        total_weight += weight

    if total_weight == 0.0:
        return 0.0
    return round(score / total_weight, 4)
