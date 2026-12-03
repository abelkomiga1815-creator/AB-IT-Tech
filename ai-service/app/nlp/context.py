"""Unified research context: title and description understood together.

The research title names the topic; the description supplies the context
needed to interpret it (the problem, objectives, methodology and application
context). This module builds a single coherent :class:`ResearchContext` from
both fields so that every downstream stage (search, relevance, similarity,
gaps, recommendations) reasons about the whole research proposal rather than
treating title and description as independent keyword bags.

Standard library only: no language model and no external API.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.nlp.keywords import Keyword, extract_keywords
from app.nlp.text import content_tokens

# Methodology / approach vocabulary. Terms here describe *how* the research
# is carried out, not *what* problem it addresses.
_METHOD_VOCAB: frozenset[str] = frozenset({
    "predict", "prediction", "predicting", "forecast", "forecasting",
    "detect", "detection", "detecting", "classify", "classification",
    "recognize", "recognition", "estimate", "estimation", "recommend",
    "recommendation", "recommending", "analyze", "analysis",
    "monitoring", "track", "tracking", "diagnose", "diagnosis",
    "identify", "identification", "assess", "assessment",
    "evaluate", "evaluation", "model", "models", "algorithm", "algorithms",
})

# Objective / intent vocabulary. Terms here describe *what* the research
# tries to achieve.
_OBJECTIVE_VOCAB: frozenset[str] = frozenset({
    "improve", "improvement", "enhance", "enhancement", "increase",
    "reduce", "reduction", "decrease", "prevent", "prevention",
    "support", "assist", "assistance", "identify", "identification",
    "risk", "risks", "performance", "outcome", "outcomes",
})

# Application-context / population vocabulary. Terms here describe *who*
# or *where* the research applies.
_CONTEXT_VOCAB: frozenset[str] = frozenset({
    "student", "students", "patient", "patients", "user", "users",
    "farmer", "farmers", "crop", "crops", "leaf", "leaves", "disease",
    "school", "schools", "university", "universities", "college",
    "hospital", "hospitals", "medical", "health", "academic",
    "rural", "urban", "mobile", "web", "application", "applications",
    "platform", "software", "system", "systems",
})


# Canonical research-term -> list of synonyms. Used to expand context terms so
# that papers using different terminology for the same concept can still be
# matched. Only multi-word phrases are mapped; single words are too generic.
_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    "temperature regulation": ("temperature control", "thermal regulation", "climate control", "temperature management"),
    "automated temperature regulation": ("automatic temperature control", "automatic temperature regulation", "automated temperature control", "thermostatic temperature control"),
    "automatic temperature regulation": ("automated temperature control", "automated temperature regulation", "automatic temperature control", "thermostatic temperature control"),
    "chick keeping": ("broiler chicks", "poultry rearing", "chick rearing", "chicken keeping", "poultry keeping", "day-old chicks"),
    "chick rearing": ("broiler chicks", "poultry rearing", "chick keeping", "chicken keeping", "poultry keeping"),
    "broiler chicks": ("chick rearing", "poultry rearing", "chick keeping", "chicken keeping", "poultry keeping"),
    "poultry house": ("poultry farm", "chicken house", "broiler house", "farm building"),
    "automatic control": ("automated control", "automatic regulation", "automated regulation", "self-regulating", "feedback control"),
    "temperature monitoring": ("temperature sensing", "climate monitoring", "environmental monitoring"),
    "temperature sensing": ("temperature monitoring", "climate monitoring", "environmental monitoring"),
    "heating control": ("temperature control", "thermal control", "climate control"),
    "manual intervention": ("manual control", "human intervention", "manual regulation"),
    "concrete curing": ("temperature-controlled curing", "controlled concrete curing",
                       "concrete temperature control", "curing chamber"),
    "automated temperature regulation": (
        "pid temperature control", "sensor-based curing control",
        "temperature-controlled curing chamber", "automatic curing control",
    ),
}


def _expand_with_synonyms(terms: tuple[str, ...]) -> tuple[str, ...]:
    """Return terms plus their synonyms, de-duplicated."""
    expanded: list[str] = list(terms)
    for term in terms:
        key = term.lower()
        if key in _SYNONYM_MAP:
            for syn in _SYNONYM_MAP[key]:
                if syn not in expanded:
                    expanded.append(syn)
    return tuple(expanded)


@dataclass(frozen=True)
class ResearchContext:
    """A coherent picture of the student's research, title + description."""
    title: str
    description: str | None
    combined_text: str          # title + " " + description (used for similarity)
    problem_terms: tuple[str, ...]    # the core research problem / phenomenon
    objective_terms: tuple[str, ...]  # what the research aims to achieve
    method_terms: tuple[str, ...]     # how the research is carried out
    context_terms: tuple[str, ...]    # who/where the research applies
    keywords: tuple[Keyword, ...]     # all extracted key terms (title + description)
    # Synonym-expanded versions of the category terms, used for fuzzy matching
    # against papers that use different terminology for the same concept.
    expanded_problem_terms: tuple[str, ...] = ()
    expanded_objective_terms: tuple[str, ...] = ()
    expanded_method_terms: tuple[str, ...] = ()
    expanded_context_terms: tuple[str, ...] = ()


def _category_for(term: str) -> str:
    """Classify a single content term into method / objective / context / problem."""
    key = term.lower()
    if key in _METHOD_VOCAB:
        return "method"
    if key in _OBJECTIVE_VOCAB:
        return "objective"
    if key in _CONTEXT_VOCAB:
        return "context"
    return "problem"


def build_context(title: str, description: str | None) -> ResearchContext:
    """Build a unified research context from the title and description.

    Title terms are weighted as the central subject; description terms supply
    the problem, objective, method and context needed to interpret the title.
    Only multi-word phrases are used as category terms, so that single common
    words do not dilute the category signal.
    """
    title = title or ""
    description = description or ""
    combined = f"{title}. {description}" if description else title
    keywords = extract_keywords(title, description)

    problem: list[str] = []
    objective: list[str] = []
    method: list[str] = []
    context: list[str] = []
    seen: set[str] = set()

    # Title key phrases are promoted first so the central subject leads.
    for keyword in keywords:
        if keyword.in_title and len(keyword.term.split()) > 1:
            key = keyword.term.strip().lower()
            if key not in seen:
                seen.add(key)
                bucket = _category_for(key)
                if bucket == "method":
                    method.append(keyword.term.strip())
                elif bucket == "objective":
                    objective.append(keyword.term.strip())
                elif bucket == "context":
                    context.append(keyword.term.strip())
                else:
                    problem.append(keyword.term.strip())

    # Remaining multi-word phrases fill each category.
    # Single-word terms are too generic to be reliable category signals.
    for keyword in keywords:
        term = keyword.term.strip()
        if len(term.split()) < 2:
            continue
        key = term.lower()
        if key in seen or not key:
            continue
        seen.add(key)
        bucket = _category_for(key)
        if bucket == "method":
            method.append(term)
        elif bucket == "objective":
            objective.append(term)
        elif bucket == "context":
            context.append(term)
        else:
            problem.append(term)

    return ResearchContext(
        title=title,
        description=description or None,
        combined_text=combined,
        problem_terms=tuple(problem),
        objective_terms=tuple(objective),
        method_terms=tuple(method),
        context_terms=tuple(context),
        keywords=tuple(keywords),
        expanded_problem_terms=_expand_with_synonyms(tuple(problem)),
        expanded_objective_terms=_expand_with_synonyms(tuple(objective)),
        expanded_method_terms=_expand_with_synonyms(tuple(method)),
        expanded_context_terms=_expand_with_synonyms(tuple(context)),
    )


def context_problem_text(context: ResearchContext) -> str:
    """A compact description of the research problem for search/relevance."""
    parts = [context.title]
    if context.problem_terms:
        parts.append(" ".join(context.problem_terms[:6]))
    if context.context_terms:
        parts.append(" ".join(context.context_terms[:6]))
    return " ".join(dict.fromkeys(parts))
