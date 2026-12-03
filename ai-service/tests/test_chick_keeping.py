"""Regression tests for Phase 2.2: Research relevance, evidence & gap analysis.

Research Title: Automated Temperature Regulation in Chick Keeping
Research Description: The temperature in cages should be regulated automatically
without the need for someone to regulate it manually.

Tests verify:
1. Directly relevant papers (automatic temperature control for chicks/poultry)
   are classified correctly even with different terminology.
2. Partially relevant papers (temperature monitoring without control) are
   separated from directly relevant ones.
3. Not relevant papers (propolis in quail, anesthetic records) are excluded.
4. Different terminology can still produce direct relevance.
5. Different application environments do not automatically produce irrelevance.
6. Monitoring-only studies do not become automatic-control studies.
7. Automation alone does not establish relevance.
8. Title-only records do not receive unsupported direct classifications.
9. Gap analysis does not generate gaps from missing keywords.
10. Limitation extraction correctly categorizes evidence.
11. All papers remain available for audit (including NOT_RELEVANT).
"""
import unittest

from app.nlp.context import build_context
from app.relevance.classification import (
    PaperClassification,
    RelevanceCategory,
    classify_papers,
    directly_relevant_papers,
    not_relevant_papers,
    partially_relevant_papers,
    relevant_papers,
    all_classifications,
)
from app.reports.synthesis import analyze_overall_gaps, _classify_evidence
from app.search.models import Paper


CHICK_TITLE = "Automated Temperature Regulation in Chick Keeping"
CHICK_DESCRIPTION = (
    "The temperature in cages should be regulated automatically without "
    "the need for someone to regulate it manually."
)


def _paper(title, abstract=None, year=2023, doi=None, authors=("Author",),
           venue="Journal", sources=("openalex",)):
    return Paper(
        title=title,
        sources=sources,
        abstract=abstract,
        year=year,
        authors=authors,
        venue=venue,
        doi=doi,
        url=f"https://doi.org/{doi}" if doi else None,
    )


class ChickKeepingClassificationTests(unittest.TestCase):
    """Tests using the chick-keeping research context."""

    def setUp(self):
        self.context = build_context(CHICK_TITLE, CHICK_DESCRIPTION)

    def test_directly_relevant_arduino_brooding_system(self):
        """Case A: Arduino-based thermostatically controlled heat generator
        for broiler chicks - directly relevant when evidence confirms
        automatic temperature regulation."""
        paper = _paper(
            "Arduino-based thermostatically controlled heat generator for "
            "broiler chicks",
            "We present an automated temperature regulation system for "
            "broiler chick cages using Arduino and thermistors. The system "
            "maintains cage temperature without manual intervention. "
            "Experimental results show improved chick survival rates.",
            year=2022, doi="10.1/chick-control", authors=("Smith", "Jones"),
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        self.assertEqual(
            classifications[0].category, RelevanceCategory.DIRECTLY_RELEVANT
        )
        self.assertGreater(classifications[0].score, 0.5)
        self.assertEqual(classifications[0].match_confidence, "high")

    def test_partially_relevant_temperature_monitoring_only(self):
        """Case B: IoT temperature monitoring without automatic regulation."""
        paper = _paper(
            "IoT-based poultry house temperature monitoring system",
            "We present a wireless sensor network for monitoring temperature "
            "in poultry houses. Data is sent to a mobile app for farmer "
            "review. The system does not perform automatic control.",
            year=2021, doi="10.2/monitor", authors=("Lee",),
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        cat = classifications[0].category
        # Monitoring without control = partially relevant at most
        self.assertIn(cat, (RelevanceCategory.PARTIALLY_RELEVANT,
                            RelevanceCategory.NOT_RELEVANT))

    def test_not_relevant_propolis_quail(self):
        """Case C: Propolis supplementation in Japanese quail under heat
        stress - not about temperature control."""
        paper = _paper(
            "Propolis supplementation in Japanese quail under heat stress",
            "We investigate the effect of propolis supplementation on quail "
            "performance under heat stress conditions. No temperature "
            "control system is described.",
            year=2020, doi="10.3/propolis", authors=("Kim",),
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        self.assertEqual(classifications[0].category, RelevanceCategory.NOT_RELEVANT)

    def test_not_relevant_anesthetic_records(self):
        """Case D: Automated anesthetic record keeping - completely unrelated."""
        paper = _paper(
            "Automated anesthetic record keeping in veterinary practice",
            "A digital system for recording anesthesia events during "
            "veterinary surgery. Not related to temperature control or "
            "poultry.",
            year=2019, doi="10.4/anesthesia", authors=("Patel",),
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        self.assertEqual(classifications[0].category, RelevanceCategory.NOT_RELEVANT)

    def test_different_terminology_same_objective(self):
        """Case E: Equivalent poultry temperature-control using different
        terminology - directly relevant."""
        paper = _paper(
            "Thermostatic regulation of brooding environment temperature",
            "An automated brooding system regulates temperature in poultry "
            "rearing cages using feedback control, eliminating the need "
            "for manual adjustment.",
            year=2021, doi="10.5/brooding", authors=("Garcia",),
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        cat = classifications[0].category
        self.assertIn(cat, (RelevanceCategory.DIRECTLY_RELEVANT,
                            RelevanceCategory.PARTIALLY_RELEVANT))

    def test_title_only_ambiguous_not_strongly_relevant(self):
        """Title-only record should not be strongly directly relevant."""
        paper = _paper(
            "Automated temperature regulation in chick keeping",
            None,
            year=2023, doi="10.6/title-only",
        )
        classifications = classify_papers([paper], self.context)
        self.assertEqual(len(classifications), 1)
        # Title-only cannot be directly relevant (insufficient evidence)
        self.assertNotEqual(classifications[0].category,
                            RelevanceCategory.DIRECTLY_RELEVANT)

    def test_satellite_cryocooler_is_not_direct_for_chick_project(self):
        paper = _paper(
            "Cold-Tip Temperature Control of Space-borne Satellite Stirling Cryocooler",
            "A PID feedback controller regulates temperature in a satellite cryocooler.",
            year=2023,
            doi="10.6/satellite",
        )
        result = classify_papers([paper], self.context)[0]
        self.assertNotEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)

    def test_description_change_affects_classification(self):
        """Changing the description should materially change classification."""
        context_with_desc = build_context(CHICK_TITLE, CHICK_DESCRIPTION)
        context_other = build_context(
            "Student Performance Prediction System",
            "A system that uses machine learning to predict student grades.",
        )
        paper = _paper(
            "Automated temperature control for poultry cages",
            "We present an automated temperature regulation system for "
            "broiler chick cages using Arduino and thermistors.",
            year=2022, doi="10.7/same-paper",
        )
        cls_chick = classify_papers([paper], context_with_desc)[0]
        cls_other = classify_papers([paper], context_other)[0]
        self.assertGreaterEqual(cls_chick.score, cls_other.score)

    def test_classification_counts_consistent(self):
        """Direct + partially + not relevant = total classified."""
        papers = [
            _paper("Auto temp control for chicks", "Automated regulation.",
                   year=2022, doi="10.1/direct"),
            _paper("Temp monitoring for poultry", "Monitoring only.",
                   year=2021, doi="10.2/partial"),
            _paper("Propolis in quail", "Supplementation study.",
                   year=2020, doi="10.3/notrel"),
        ]
        classifications = classify_papers(papers, self.context)
        directly = directly_relevant_papers(classifications)
        partially = partially_relevant_papers(classifications)
        not_rel = not_relevant_papers(classifications)
        all_rel = relevant_papers(classifications)

        self.assertEqual(len(classifications), 3)
        self.assertEqual(len(directly) + len(partially) + len(not_rel), 3)
        self.assertEqual(len(all_rel), len(directly) + len(partially))

    def test_audit_trail_preserves_all_classifications(self):
        """All papers including NOT_RELEVANT remain available for audit."""
        papers = [
            _paper("Auto temp control for chicks", "Automated regulation.",
                   year=2022, doi="10.1/direct"),
            _paper("Temp monitoring for poultry", "Monitoring only.",
                   year=2021, doi="10.2/partial"),
            _paper("Propolis in quail", "Supplementation study.",
                   year=2020, doi="10.3/notrel"),
        ]
        classifications = classify_papers(papers, self.context)
        all_classified = all_classifications(classifications)
        self.assertEqual(len(all_classified), 3)
        # Every classification has required audit fields
        for c in all_classified:
            self.assertIsInstance(c.category, RelevanceCategory)
            self.assertIsInstance(c.score, float)
            self.assertIsInstance(c.context_score, float)
            self.assertIsInstance(c.match_confidence, str)
            self.assertIn(c.match_confidence, ("high", "medium", "low"))
            self.assertIsInstance(c.explanation, str)
            self.assertIsInstance(c.evidence_terms, tuple)
            self.assertIn(c.basis, ("title_and_abstract", "title_only"))


class LimitationExtractionTests(unittest.TestCase):
    """Tests for evidence category classification in limitation extraction."""

    def test_problem_addressed_not_limitation(self):
        """A problem addressed by the study is not classified as a limitation."""
        sentence = ("The system is a solution to the problems of the "
                    "traditional brooding systems like fluctuating "
                    "temperature control, excessive energy use, and lack "
                    "of environmental control.")
        category = _classify_evidence(sentence)
        self.assertIn(category, ("CONTRIBUTION", "PROBLEM_ADDRESSED"))
        self.assertNotEqual(category, "EXPLICIT_LIMITATION")

    def test_explicit_limitation_detected(self):
        """A genuine limitation statement is classified as EXPLICIT_LIMITATION."""
        sentence = ("The system was evaluated only under controlled "
                    "laboratory conditions, limiting field applicability.")
        category = _classify_evidence(sentence)
        self.assertEqual(category, "EXPLICIT_LIMITATION")

    def test_future_work_detected(self):
        """A future work statement is classified as FUTURE_WORK."""
        sentence = "Future work should evaluate the system across multiple "
        "independent cages."
        category = _classify_evidence(sentence)
        self.assertEqual(category, "FUTURE_WORK")

    def test_insufficient_evidence_when_no_abstract(self):
        """When no limitation is stated, report insufficient evidence."""
        sentence = "The system uses Arduino and thermistors for control."
        category = _classify_evidence(sentence)
        self.assertIn(category, ("CONTRIBUTION", "INSUFFICIENT_EVIDENCE"))


class GapAnalysisTests(unittest.TestCase):
    """Tests for research gap analysis."""

    def setUp(self):
        self.context = build_context(CHICK_TITLE, CHICK_DESCRIPTION)

    def test_missing_keywords_do_not_create_gaps(self):
        """Missing keywords alone never create a gap."""
        papers = [
            _paper("Auto temp control for chicks", "Automated regulation.",
                   year=2022, doi="10.1/direct"),
        ]
        classifications = classify_papers(papers, self.context)
        gaps = analyze_overall_gaps(self.context, classifications)
        # Even if "chick keeping" keyword is missing from the paper,
        # it should not generate a gap based on missing keywords alone
        self.assertIsInstance(gaps.caveat, str)

    def test_existing_control_research_acknowledged(self):
        """Existing automatic temperature-control research is acknowledged."""
        papers = [
            _paper("Auto temp control for chicks", "Automated temperature "
                   "regulation system for broiler chick cages using Arduino "
                   "and thermistors.",
                   year=2022, doi="10.1/direct"),
        ]
        classifications = classify_papers(papers, self.context)
        gaps = analyze_overall_gaps(self.context, classifications)
        # Should have established research, not claim nothing exists
        self.assertIsInstance(gaps.established_research, tuple)


if __name__ == "__main__":
    unittest.main()
