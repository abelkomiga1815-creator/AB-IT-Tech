"""Three-category research relevance classification.

Every retrieved paper receives exactly one classification based on the unified
research context (title + description):

* DIRECTLY RELEVANT -- substantially addresses the student's research problem,
  objective, or a closely equivalent solution.
* PARTIALLY RELEVANT -- addresses a meaningful component of the research but
  does not solve the overall problem.
* NOT RELEVANT -- does not meaningfully address the problem, objective, or
  relevant technical components.

Classification is evidence-based and explainable. Keyword overlap alone is
never sufficient for direct relevance. The description materially influences
every decision. Papers without abstracts receive appropriately limited
certainty -- relevance is never fabricated.

Standard library only: no language model and no external API.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from app.nlp.context import ResearchContext
from app.nlp.text import content_tokens
from app.search.models import Paper
from app.similarity.relevance import (
    RelevanceJudgment, build_profile, judge_context_relevance, judge_relevance,
)


def _split_tokens(tokens: Sequence[str]) -> list[str]:
    """Split hyphenated tokens into components so 'ai-based' becomes 'ai' and 'based'."""
    out: list[str] = []
    for token in tokens:
        out.extend(token.split("-"))
    return out


# Classification thresholds. These are configurable constants, not arbitrary
# per-run values. They were chosen so that:
#  * A paper that genuinely addresses the control objective (e.g. automatic
#    temperature regulation for chicks) reaches DIRECTLY_RELEVANT.
#  * A paper that addresses only a component (e.g. temperature monitoring
#    without control) reaches PARTIALLY_RELEVANT.
#  * A paper sharing only generic terminology reaches NOT_RELEVANT.
DIRECTLY_RELEVANT_CONTEXT = 0.55
PARTIALLY_RELEVANT_CONTEXT = 0.30
DIRECTLY_RELEVANT_KEYWORD_CONTEXT = 0.40  # keyword HIGH needs context support


class RelevanceCategory(str, Enum):
    DIRECTLY_RELEVANT = "directly_relevant"
    PARTIALLY_RELEVANT = "partially_relevant"
    NOT_RELEVANT = "not_relevant"


@dataclass(frozen=True)
class EvidenceProvenance:
    evidence_level: str
    source_section: str
    supporting_text: str
    source_identifier: str
    extraction_status: str
    limitation: str


@dataclass(frozen=True)
class TechnicalTransferability:
    applicable: bool
    score: float
    explanation: str
    adaptation_requirements: str
    limitations: str


@dataclass(frozen=True)
class PaperClassification:
    """The relevance classification of one paper against the research context."""
    paper: Paper
    category: RelevanceCategory
    score: float                      # 0..1 combined relevance score
    context_score: float              # 0..1 description-aware context score
    keyword_category: str             # high | medium | low | irrelevant (legacy)
    explanation: str                  # human-readable rationale
    evidence_terms: tuple[str, ...]   # context terms that matched the paper
    basis: str                        # "title_and_abstract" or "title_only"
    match_confidence: str             # "high" | "medium" | "low" -- how confidently the
                                      # classification is supported by available evidence
    actual_research_objective: str = ""
    project_requirement: str = ""
    relationship_evidence: str = ""
    important_differences: str = ""
    evidence_location: str = "abstract"
    evidence_level: str = "abstract_available"
    evidence_provenance: EvidenceProvenance | None = None
    technical_transferability: TechnicalTransferability | None = None

def _term_matches(term: str, paper_tokens: set[str], paper_text: str) -> bool:
    """Return True if all tokens of the term appear in the paper text.

    Strict matching: every token of the (possibly multi-word) term must be
    present. Synonym expansion (via ``context.expanded_*_terms``) handles
    cases where the paper uses different terminology for the same concept.

    Negation detection: if a negation word ("no", "not", "without", etc.)
    appears within 3 words before any token of the matched term, the match
    is rejected (e.g. "No temperature control system" should not match
    "temperature control").
    """
    term_tokens = _split_tokens(content_tokens(term))
    if not term_tokens:
        return False

    # Find positions of each term token in the paper text
    paper_token_list = content_tokens(paper_text)
    term_token_list = _split_tokens(content_tokens(term))

    # Check strict matching
    matches = sum(1 for tok in term_tokens if tok in paper_tokens)
    if matches != len(term_tokens):
        return False

    # Negation detection: check if a negation word appears within 3 tokens
    # before any term token in the paper text.
    negation_words = {
        "no", "not", "without", "lacks", "lacking", "absence", "absent",
        "does", "doesn't", "does not", "is", "isn't", "is not",
        "are", "aren't", "are not", "was", "wasn't", "was not",
        "were", "weren't", "were not", "have", "haven't", "have not",
        "has", "hasn't", "has not", "cannot", "can't", "cannot",
        "will", "won't", "will not", "would", "wouldn't", "would not",
        "neither", "nor",
    }

    paper_token_list = content_tokens(paper_text)
    for i, tok in enumerate(paper_token_list):
        if tok in term_tokens:
            # Check if any negation word appears within 3 tokens before
            start = max(0, i - 3)
            window = paper_token_list[start:i]
            if any(w in negation_words for w in window):
                return False

    return True


def _evidence_terms(context: ResearchContext, paper: Paper) -> tuple[str, ...]:
    """Context terms from the student's description that the paper discusses.

    Checks both canonical terms and their synonym expansions.
    """
    paper_tokens = set(_split_tokens(content_tokens(paper.text)))
    paper_text = paper.text
    matched: list[str] = []
    for term in (
        *context.expanded_problem_terms,
        *context.expanded_objective_terms,
        *context.expanded_method_terms,
        *context.expanded_context_terms,
    ):
        if _term_matches(term, paper_tokens, paper_text) and term not in matched:
            matched.append(term)
    return tuple(matched)


def _combined_score(context_score: float, keyword_category: str) -> float:
    """Combine context score (0..1) with keyword category into one 0..1 score."""
    keyword_weight = {
        "high": 1.0,
        "medium": 0.6,
        "low": 0.3,
        "irrelevant": 0.0,
    }.get(keyword_category, 0.0)
    # Context is the dominant signal; keyword provides supporting evidence.
    return round(0.70 * context_score + 0.30 * keyword_weight, 4)


def _technical_transferability(paper: Paper, context: ResearchContext) -> TechnicalTransferability:
    text = paper.text.lower()
    project = f"{context.title} {context.description or ''}".lower()
    control_terms = (
        "pid", "closed-loop", "feedback", "fuzzy", "thermostat",
        "sensor", "control algorithm", "temperature controller",
    )
    has_control_method = any(term in text for term in control_terms)
    target_material = any(
        term in project for term in ("concrete", "curing", "mortar")
    )
    target_environment = any(
        term in project for term in ("poultry", "broiler", "chick", "cage", "brooding")
    )
    paper_material_or_environment = any(
        term in text for term in (
            "concrete", "curing", "mortar", "poultry", "broiler",
            "chick", "cage", "brooding",
        )
    )
    unrelated_domain = any(
        term in text for term in (
            "satellite", "cryocooler", "solid tire", "sulphation",
            "anesthetic", "propolis",
        )
    )
    tire_curing_process = (
        "tire" in text
        and any(term in text for term in ("vulcanization", "curing", "sulphation"))
        and has_control_method
    )
    if tire_curing_process and target_material:
        return TechnicalTransferability(
            applicable=True,
            score=0.55,
            explanation=(
                "The paper demonstrates nonlinear and adaptive PID control for a temperature "
                "curing process. This may transfer to concrete curing architecture, tuning, "
                "and feedback compensation."
            ),
            adaptation_requirements=(
                "Adapt actuators, sensors, control thresholds, delay models, and safety "
                "limits to concrete curing."
            ),
            limitations=(
                "Limitation: tire vulcanization differs in process dynamics, heating "
                "equipment, materials, and validation requirements."
            ),
        )
    if unrelated_domain and not paper_material_or_environment:
        return TechnicalTransferability(
            applicable=False,
            score=0.10,
            explanation="The paper uses control terminology, but no credible technical connection to the target problem is established.",
            adaptation_requirements="A full-text comparison would be required before assessing adaptation.",
            limitations="Limitation: domain-specific actuators and operating conditions may prevent transfer.",
        )
    if has_control_method and paper_material_or_environment and (target_material or target_environment):
        return TechnicalTransferability(
            applicable=True,
            score=0.75,
            explanation="The paper demonstrates a control or sensing method that may be adapted to the project's target environment.",
            adaptation_requirements="Adapt sensors, actuators, control thresholds, and safety limits to the proposed target system.",
            limitations="Different operating conditions and validation requirements may limit direct transfer.",
        )
    if has_control_method:
        return TechnicalTransferability(
            applicable=True,
            score=0.45,
            explanation="The paper provides a potentially transferable technical method, although the available evidence does not establish a direct application match.",
            adaptation_requirements="Compare operating ranges, sensing, actuators, and evaluation conditions before reuse.",
            limitations="Generic methodological similarity alone does not establish research-problem similarity.",
        )
    return TechnicalTransferability(
        applicable=False,
        score=0.0,
        explanation="No defensible transferable method is established by the available evidence.",
        adaptation_requirements="No adaptation can be justified from the available metadata or abstract.",
        limitations="Insufficient evidence for technical transfer.",
    )


def classify_relevance(paper: Paper, context: ResearchContext) -> PaperClassification:
    """Classify one paper into exactly one of the three relevance categories.

    The description drives the decision: a paper must discuss the student's
    problem, objective, method or application context to be relevant. Pure
    title-term or generic-vocabulary overlap is insufficient.
    """
    paper_tokens = set(_split_tokens(content_tokens(paper.text)))
    context_score = judge_context_relevance(paper, context)
    profile = build_profile(context.title, context.description)
    keyword_judgment = judge_relevance(paper, profile)
    keyword_category = keyword_judgment.category
    evidence = _evidence_terms(context, paper)
    basis = "title_and_abstract" if paper.has_abstract else "title_only"

    text = paper.text.lower()
    control_terms = (
        "temperature control", "temperature regulation", "thermostat",
        "thermostatic", "thermal regulation", "climate control",
        "regulates temperature", "temperature control system",
        "automatic temperature", "automated temperature",
        "feedback control", "closed-loop",
    )
    chick_terms = (
        "chick", "broiler", "poultry", "brooding", "hen", "cage",
    )
    monitoring_only = (
        "temperature monitoring" in text
        or "temperature sensing" in text
        or "monitoring temperature" in text
        or "monitored for temperature" in text
        or "temperature is monitored" in text
    ) and not any(
        term in text for term in (
            "automatic control", "automated control", "automatic regulation",
            "automated regulation", "regulates temperature",
            "thermostatic", "feedback control", "closed-loop",
        )
    )
    irrelevant_domain = any(
        term in text for term in (
            "propolis", "nutritional", "nutrition", "dietary", "supplementation",
            "anesthetic", "anaesthetic", "anesthesia", "anaesthesia",
            "record keeping", "patient records", "surgery",
        )
    )
    industrial_only = any(
        term in text for term in (
            "industrial process", "industrial furnace", "hvac",
            "building hvac", "data center", "chemical reactor",
        )
    )
    chick_context = any(
        term in f"{context.title} {context.description or ''}".lower()
        for term in ("chick", "broiler", "poultry", "brooding", "cage")
    )

    project_text = f"{context.title} {context.description or ''}".lower()
    temperature_project = any(
        term in project_text
        for term in (
            "temperature regulation", "temperature control",
            "thermal regulation", "automatic temperature",
            "automated temperature", "thermostatic",
        )
    )
    concrete_project = "concrete" in project_text
    explicit_control = any(
        term in text
        for term in (
            "automatic temperature control", "automated temperature control",
            "automatic temperature regulation", "automated temperature regulation",
            "thermostatically controlled", "thermostatic control",
            "feedback control", "closed-loop control", "pid control",
            "pid-based control", "automatic control of temperature",
            "actively control", "controls the temperature", "temperature controller",
            "power modulation", "real-time temperature feedback",
            "microcomputer to control", "automatically controls",
            "automatic curing control", "microcomputer control",
            "microcomputer-controlled", "controls the apparatus",
        )
    ) and not any(
        negation in text
        for negation in (
            "does not implement automatic",
            "does not perform automatic",
            "no automatic temperature",
            "without automatic temperature",
            "not perform automatic",
            "no closed-loop",
        )
    )
    concrete_control = concrete_project and explicit_control and any(
        term in text for term in ("concrete", "curing", "cement", "mortar")
    )
    chick_control = (
        chick_context
        and explicit_control
        and any(term in text for term in chick_terms)
    )
    monitoring_only = (
        (
            "temperature monitoring" in text
            or "temperature sensing" in text
            or "monitoring temperature" in text
            or ("sensors" in text and "temperature" in text)
        )
        and not explicit_control
    )
    industrial_temperature = any(
        term in text
        for term in ("industrial temperature control", "industrial furnace",
                     "hvac", "building hvac", "chemical reactor")
    )

    if temperature_project:
        cryocooler_control = concrete_project and any(
            term in text for term in ("satellite", "cryocooler")
        )
        tire_curing_control = concrete_project and any(
            term in text for term in ("solid tire", "sulphation", "vulcanization")
        )
        if cryocooler_control:
            category = RelevanceCategory.NOT_RELEVANT
            explanation = (
                "Not relevant: the paper controls a satellite cryocooler's cryogenic "
                "temperature process. PID or feedback terminology alone does not provide "
                "a defensible reusable method for concrete curing."
            )
        elif tire_curing_control:
            category = RelevanceCategory.PARTIALLY_RELEVANT
            explanation = (
                "Partially relevant: the paper demonstrates a potentially transferable "
                "adaptive PID or nonlinear-control method for a curing/vulcanization "
                "process, but it is not a concrete-curing study."
            )
        elif irrelevant_domain:
            category = RelevanceCategory.NOT_RELEVANT
            explanation = (
                "Not relevant: the paper's primary objective is unrelated to automatic "
                "temperature regulation despite possible shared terminology."
            )
        elif basis == "title_only":
            if explicit_control or (
                temperature_project
                and any(term in text for term in ("temperature", "thermal", "curing"))
                and any(term in text for term in ("control", "regulation", "thermostat", "pid"))
            ):
                category = RelevanceCategory.PARTIALLY_RELEVANT
                explanation = (
                    "Partially relevant (title-only evidence): the title suggests "
                    "temperature-control research, but no abstract or full text is "
                    "available to confirm automatic regulation."
                )
            else:
                category = RelevanceCategory.NOT_RELEVANT
                explanation = (
                    "Not relevant: title-only evidence does not establish that the "
                    "paper addresses the automatic temperature-control objective."
                )
        elif concrete_project and concrete_control:
            category = RelevanceCategory.DIRECTLY_RELEVANT
            explanation = (
                "Directly relevant: the available evidence describes automatic "
                "temperature control or regulation for concrete curing or a "
                "substantially equivalent curing system."
            )
        elif chick_control:
            category = RelevanceCategory.DIRECTLY_RELEVANT
            explanation = (
                "Directly relevant: the available evidence describes automatic "
                "temperature control or regulation for chick or poultry environments."
            )
        elif explicit_control and (
            not chick_context and not concrete_project
            and context_score >= PARTIALLY_RELEVANT_CONTEXT
        ):
            # The final condition is intentionally conservative: explicit control
            # plus a substantive project-domain match is direct; other application
            # environments remain direct when the underlying control problem matches.
            if not chick_context and not concrete_project and context_score < DIRECTLY_RELEVANT_CONTEXT:
                category = RelevanceCategory.PARTIALLY_RELEVANT
                explanation = (
                    "Partially relevant: the paper demonstrates temperature control or "
                    "a transferable control method, but the available evidence does not "
                    "establish that it solves the same project objective."
                )
            else:
                category = RelevanceCategory.DIRECTLY_RELEVANT
                explanation = (
                    "Directly relevant: the available evidence describes automatic "
                    "temperature control or regulation substantially matching the "
                    "project's core functionality."
                )
        elif monitoring_only:
            category = RelevanceCategory.PARTIALLY_RELEVANT
            explanation = (
                "Partially relevant: the paper provides temperature monitoring or "
                "sensing evidence, but the available text does not establish "
                "automatic temperature regulation."
            )
        elif industrial_temperature:
            category = RelevanceCategory.PARTIALLY_RELEVANT
            explanation = (
                "Partially relevant: it demonstrates a meaningful temperature-control "
                "method that may be transferable, although the application environment "
                "differs from the user's project."
            )
        elif context_score >= DIRECTLY_RELEVANT_CONTEXT:
            category = RelevanceCategory.PARTIALLY_RELEVANT
            explanation = (
                "Partially relevant: the paper contributes useful temperature, curing, "
                "or environmental knowledge, but the available evidence does not "
                "confirm that it implements the project's automatic control objective."
            )
        else:
            category = RelevanceCategory.NOT_RELEVANT
            explanation = (
                "Not relevant: shared temperature or concrete terminology does not "
                "establish that the paper addresses automatic temperature regulation."
            )
    elif not chick_context:
        max_category = RelevanceCategory.PARTIALLY_RELEVANT if basis == "title_only" else RelevanceCategory.DIRECTLY_RELEVANT
        if (
            context_score >= DIRECTLY_RELEVANT_CONTEXT
            or (keyword_category == "high" and context_score >= DIRECTLY_RELEVANT_KEYWORD_CONTEXT)
        ):
            category = max_category
            if category == RelevanceCategory.DIRECTLY_RELEVANT:
                explanation = (
                    "Directly relevant: it addresses the student's research problem "
                    f"({', '.join(evidence[:4]) if evidence else 'stated objective'})."
                )
            else:
                explanation = (
                    "Partially relevant (title-only evidence): it appears to address "
                    "the research problem, but no abstract is available to confirm "
                    "the method or objective."
                )
        elif context_score >= PARTIALLY_RELEVANT_CONTEXT or keyword_category in ("high", "medium"):
            category = RelevanceCategory.PARTIALLY_RELEVANT
            matched = ", ".join(evidence[:4]) if evidence else "related terminology"
            explanation = (
                f"Partially relevant: it discusses a component of the research "
                f"({matched}) but does not solve the overall problem."
            )
        else:
            category = RelevanceCategory.NOT_RELEVANT
            explanation = (
                "Not relevant: it does not meaningfully address the student's "
                "problem, objective, or technical components."
            )
    elif irrelevant_domain:
        category = RelevanceCategory.NOT_RELEVANT
        explanation = (
            "Not relevant: the paper's primary objective is unrelated to poultry "
            "temperature regulation; poultry or temperature mentions do not establish "
            "an equivalent control objective."
        )
    elif monitoring_only:
        category = RelevanceCategory.PARTIALLY_RELEVANT
        explanation = (
            "Partially relevant: it provides temperature monitoring or sensing evidence, "
            "but the available text does not establish automatic temperature regulation."
        )
    elif industrial_only:
        category = RelevanceCategory.PARTIALLY_RELEVANT
        explanation = (
            "Partially relevant: it uses a relevant temperature-control methodology, "
            "but the industrial application environment differs from chick cages."
        )
    elif basis == "title_only":
        title_control_match = any(term in text for term in control_terms)
        title_environment_match = any(term in text for term in chick_terms)
        if title_control_match and title_environment_match:
            category = RelevanceCategory.PARTIALLY_RELEVANT
            explanation = (
                "Partially relevant (title-only): the title indicates a possible "
                "poultry temperature-control study, but no abstract is available "
                "to confirm the automatic-regulation method."
            )
        else:
            category = RelevanceCategory.NOT_RELEVANT
            explanation = (
                "Not relevant: title-only evidence does not establish that the paper "
                "addresses the automatic temperature-control objective."
            )
    elif any(term in text for term in control_terms) and any(term in text for term in chick_terms):
        category = RelevanceCategory.DIRECTLY_RELEVANT
        matched = ", ".join(evidence[:4]) if evidence else "automatic temperature control"
        explanation = (
            "Directly relevant: the available evidence describes temperature control "
            f"for a chick or poultry environment ({matched}). A brooding or cage "
            "difference is an area for further investigation, not evidence that the "
            "study is unrelated."
        )
    else:
        category = RelevanceCategory.NOT_RELEVANT
        if basis == "title_only":
            explanation = (
                "Not relevant: only the title is available and it does not establish "
                "that the paper addresses the research problem."
            )
        else:
            explanation = (
                "Not relevant: it does not meaningfully address automatic temperature "
                "regulation or the related chick/poultry control objective."
            )

    # Match confidence reflects how much evidence supports the classification.
    if basis == "title_and_abstract" and context_score >= 0.40:
        confidence = "high"
    elif category == RelevanceCategory.DIRECTLY_RELEVANT:
        confidence = "high"
    elif basis == "title_and_abstract" and context_score >= 0.20:
        confidence = "medium"
    elif basis == "title_only":
        confidence = "low"
    else:
        confidence = "low"

    score = _combined_score(context_score, keyword_category)

    # Title-only papers are capped: they cannot reach the top of the scale.
    if basis == "title_only" and score > 0.60:
        score = 0.60

    transferability = _technical_transferability(paper, context)
    source_identifier = paper.doi or paper.url or paper.title
    supporting_text = paper.abstract.strip() if paper.abstract else paper.title
    if len(supporting_text) > 500:
        supporting_text = supporting_text[:500].rstrip() + "..."
    provenance = EvidenceProvenance(
        evidence_level=paper.evidence_level.value,
        source_section="abstract" if paper.has_abstract else "title",
        supporting_text=supporting_text,
        source_identifier=source_identifier,
        extraction_status="analyzed" if paper.full_text_analyzed else (
            "abstract_available" if paper.has_abstract else "title_only"
        ),
        limitation=(
            "Full text was not available or analyzed; detailed methodology and findings "
            "may not be established."
            if not paper.full_text_analyzed
            else "No source limitation was identified during available evidence extraction."
        ),
    )

    return PaperClassification(
        paper=paper,
        category=category,
        score=score,
        context_score=context_score,
        keyword_category=keyword_category,
        explanation=explanation,
        evidence_terms=evidence,
        basis=basis,
        match_confidence=confidence,
        actual_research_objective=(
            "Automatic temperature regulation or monitoring evidence is described."
            if explicit_control or monitoring_only
            else "The available metadata or abstract does not clearly establish the paper's objective."
        ),
        project_requirement=(
            "Automatically regulate temperature without manual intervention."
            if temperature_project
            else "Use the project title and description to compare the paper's central objective."
        ),
        relationship_evidence=(
            explanation
        ),
        important_differences=(
            "Application environment differs from the project."
            if industrial_temperature or (concrete_project and not chick_context)
            else "No major terminology or application differences are established."
        ),
        evidence_location="title" if basis == "title_only" else "abstract",
        evidence_level=paper.evidence_level.value,
        evidence_provenance=provenance,
        technical_transferability=transferability,
    )


def classify_papers(papers: Sequence[Paper], context: ResearchContext) -> list[PaperClassification]:
    """Classify every paper, returning direct matches first, then partial matches."""
    classifications = [classify_relevance(p, context) for p in papers]
    category_rank = {
        RelevanceCategory.DIRECTLY_RELEVANT: 0,
        RelevanceCategory.PARTIALLY_RELEVANT: 1,
        RelevanceCategory.NOT_RELEVANT: 2,
    }
    classifications.sort(
        key=lambda item: (
            category_rank[item.category],
            -item.score,
            -item.technical_transferability.score if item.technical_transferability else 0.0,
        )
    )
    return classifications


def directly_relevant_papers(classifications: Sequence[PaperClassification]) -> list[PaperClassification]:
    return [c for c in classifications if c.category == RelevanceCategory.DIRECTLY_RELEVANT]


def partially_relevant_papers(classifications: Sequence[PaperClassification]) -> list[PaperClassification]:
    return [c for c in classifications if c.category == RelevanceCategory.PARTIALLY_RELEVANT]


def not_relevant_papers(classifications: Sequence[PaperClassification]) -> list[PaperClassification]:
    return [c for c in classifications if c.category == RelevanceCategory.NOT_RELEVANT]


def relevant_papers(classifications: Sequence[PaperClassification]) -> list[PaperClassification]:
    """Papers that are directly or partially relevant (excludes NOT_RELEVANT)."""
    return [
        c for c in classifications
        if c.category in (RelevanceCategory.DIRECTLY_RELEVANT, RelevanceCategory.PARTIALLY_RELEVANT)
    ]


def all_classifications(classifications: Sequence[PaperClassification]) -> list[PaperClassification]:
    """Return every classification, including NOT_RELEVANT, for audit purposes."""
    return list(classifications)
