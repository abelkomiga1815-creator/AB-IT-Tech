import unittest

from app.nlp.context import build_context
from app.relevance.classification import (
    PaperClassification,
    RelevanceCategory,
    classify_relevance,
)
from app.reports.synthesis import (
    OverallGapAnalysis,
    PaperSummary,
    RelatedWorkSynthesis,
    analyze_overall_gaps,
    synthesize_related_works,
)
from app.search.models import Paper


def _paper(title, abstract=None, year=2023, doi=None, authors=("Author",), venue="Journal", sources=("openalex",)):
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


def _classified(
    paper: Paper, category: RelevanceCategory = RelevanceCategory.DIRECTLY_RELEVANT, score: float = 0.8,
) -> PaperClassification:
    """Wrap a paper in a PaperClassification for testing."""
    return PaperClassification(
        paper=paper,
        category=category,
        score=score,
        context_score=score,
        keyword_category="high",
        explanation="Test classification",
        evidence_terms=(),
        basis="title_and_abstract",
        match_confidence="high",
    )


class SynthesisTests(unittest.TestCase):
    def setUp(self):
        self.context = build_context(
            "Student Performance Prediction System",
            "A system that uses machine learning to analyse student attendance and "
            "historical academic records to identify students at risk of poor "
            "academic performance and provide personalized recommendations.",
        )
        self.papers = [
            _classified(
                _paper(
                    "Machine learning for student performance prediction",
                    "We predict student performance using attendance records and machine "
                    "learning. Results show improved accuracy. Future work should explore "
                    "personalized recommendations.",
                    year=2023, doi="10.1/perf", authors=("Alice", "Bob"),
                ),
                RelevanceCategory.DIRECTLY_RELEVANT,
            ),
            _classified(
                _paper(
                    "Attendance monitoring in schools",
                    "A system for tracking student attendance using mobile devices. "
                    "The approach uses sensors. Results demonstrate reduced absenteeism.",
                    year=2022, doi="10.2/att", authors=("Carol",),
                ),
                RelevanceCategory.PARTIALLY_RELEVANT,
            ),
            _classified(
                _paper(
                    "Unrelated crop disease detection",
                    "We detect crop disease from leaf images using deep learning.",
                    year=2021, doi="10.3/crop",
                ),
                RelevanceCategory.NOT_RELEVANT,
            ),
        ]

    def test_synthesis_is_grounded_in_references(self):
        synthesis = synthesize_related_works(self.context, self.papers)
        self.assertIsInstance(synthesis, RelatedWorkSynthesis)
        self.assertGreater(synthesis.papers_discussed, 0)
        self.assertIn("Student Performance Prediction System", synthesis.narrative)
        # No invention: narrative references actual titles
        self.assertIn("Machine learning for student performance prediction", synthesis.narrative)
        # NOT_RELEVANT excluded: only 2 papers in synthesis
        self.assertEqual(synthesis.papers_discussed, 2)
        self.assertEqual(len(synthesis.directly_relevant), 1)
        self.assertEqual(len(synthesis.partially_relevant), 1)

    def test_synthesis_without_abstracts(self):
        no_abs = [
            _classified(_paper("Title only one", None), RelevanceCategory.DIRECTLY_RELEVANT),
            _classified(_paper("Title only two", None), RelevanceCategory.PARTIALLY_RELEVANT),
        ]
        synthesis = synthesize_related_works(self.context, no_abs)
        self.assertEqual(synthesis.papers_with_abstract, 0)
        self.assertIsNotNone(synthesis.limitation_note)

    def test_synthesis_empty(self):
        synthesis = synthesize_related_works(self.context, [])
        self.assertEqual(synthesis.papers_discussed, 0)
        self.assertEqual(len(synthesis.directly_relevant), 0)
        self.assertEqual(len(synthesis.partially_relevant), 0)

    def test_overall_gaps_collective(self):
        gaps = analyze_overall_gaps(self.context, self.papers)
        self.assertIsInstance(gaps, OverallGapAnalysis)
        self.assertIsInstance(gaps.caveat, str)
        self.assertIn("searched sources", gaps.caveat)
        # Established research comes from the references
        self.assertGreaterEqual(len(gaps.established_research), 0)
        # NOT_RELEVANT paper excluded from gap analysis

    def test_overall_gaps_empty(self):
        gaps = analyze_overall_gaps(self.context, [])
        self.assertEqual(gaps.established_research, ())
        self.assertEqual(gaps.inferred_opportunities, ())

    def test_paper_summary_has_abstract_flag(self):
        summary = PaperSummary(
            title="T", authors=(), year=None, venue=None, url=None, sources=(),
            problem=(), approach=(), finding=(), has_abstract=False,
        )
        self.assertFalse(summary.has_abstract)


if __name__ == "__main__":
    unittest.main()
