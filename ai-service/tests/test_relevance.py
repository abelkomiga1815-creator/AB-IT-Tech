"""Relevance evaluation tests.

These check *actual relevance decisions*, not just HTTP 200. The central example is the one from
the task: "AI-Based Student Performance Prediction System" must rank genuinely related student
performance papers above papers that merely share "AI", "machine learning" or "prediction".
"""
from __future__ import annotations

import unittest

from app.similarity.relevance import (
    HIGH, MEDIUM, LOW, IRRELEVANT, LOW_SCORE, build_profile, is_relevant, judge_relevance,
)
from app.search.models import Paper

ORIGINAL_TITLE = "AI-Based Student Performance Prediction System"


def paper(title: str, abstract: str, year: int = 2020, doi: str | None = None) -> Paper:
    return Paper(title=title, sources=("openalex",), abstract=abstract, year=year, doi=doi)


class StudentPerformanceRelevanceTests(unittest.TestCase):
    """The task's example domain."""

    def setUp(self):
        self.profile = build_profile(ORIGINAL_TITLE, None)

    def relevant(self, title, abstract):
        return judge_relevance(paper(title, abstract), self.profile)

    def test_related_student_performance_papers_are_ranked_high(self):
        candidates = [
            ("Machine Learning-Based Prediction of University Student Academic Performance",
             "We predict university student academic performance using machine learning and "
             "educational data mining."),
            ("Predicting Student Academic Outcomes Using Educational Data Mining",
             "This study predicts student outcomes with educational data mining models."),
            ("Early Identification of At-Risk Students Using Machine Learning",
             "We identify at-risk students early using machine learning on academic records."),
        ]
        for title, abstract in candidates:
            judgment = self.relevant(title, abstract)
            self.assertIn(judgment.category, (HIGH, MEDIUM), title)
            self.assertTrue(is_relevant(judgment), title)
            self.assertGreater(judgment.score, 0.4, title)

    def test_unrelated_papers_sharing_ai_and_prediction_are_not_relevant(self):
        candidates = [
            ("AI-Based Medical Image Classification",
             "We classify medical images from X-rays using deep learning."),
            ("Machine Learning for Agricultural Crop Yield Prediction",
             "We predict crop yield for farms using machine learning on satellite data."),
            ("Artificial Intelligence in Financial Fraud Detection",
             "We detect financial fraud in banking transactions using AI models."),
        ]
        for title, abstract in candidates:
            judgment = self.relevant(title, abstract)
            self.assertEqual(judgment.category, IRRELEVANT, title)
            self.assertFalse(is_relevant(judgment), title)
            self.assertLess(judgment.score, LOW_SCORE, title)
            self.assertIn("no meaningful terms", judgment.explanation)

    def test_irrelevant_papers_are_excluded_from_related_work(self):
        related = [paper("AI-Based Medical Image Classification", "We classify X-rays."),
                   paper("Machine Learning-Based Prediction of University Student Academic Performance",
                        "We predict student performance.")]
        judged = [judge_relevance(p, self.profile) for p in related]
        included = [j for j in judged if is_relevant(j)]
        self.assertEqual(len(included), 1)
        self.assertEqual(included[0].paper.title,
                         "Machine Learning-Based Prediction of University Student Academic Performance")


class OtherDomainsRelevanceTests(unittest.TestCase):
    """Additional domains to confirm the behaviour is not tuned to one example."""

    def test_climate_domain(self):
        profile = build_profile("Predicting Urban Air Quality with Sensor Networks", None)
        relevant = judge_relevance(paper("Urban Air Quality Forecasting Using Low-Cost Sensors",
                                         "We forecast air quality in cities with sensor networks."), profile)
        irrelevant = judge_relevance(paper("AI for Stock Market Prediction",
                                           "We predict stock prices using machine learning."), profile)
        self.assertIn(relevant.category, (HIGH, MEDIUM))
        self.assertEqual(irrelevant.category, IRRELEVANT)
        self.assertTrue(is_relevant(relevant))
        self.assertFalse(is_relevant(irrelevant))

    def test_health_domain(self):
        profile = build_profile("Diabetic Retinopathy Detection from Retinal Images", None)
        relevant = judge_relevance(paper("Detecting Diabetic Retinopathy in Fundus Photographs",
                                         "Deep learning for retinal disease screening."), profile)
        irrelevant = judge_relevance(paper("Student Performance Prediction Using Machine Learning",
                                           "We predict student grades."), profile)
        self.assertIn(relevant.category, (HIGH, MEDIUM))
        self.assertEqual(irrelevant.category, IRRELEVANT)

    def test_generic_terms_alone_never_make_a_paper_relevant(self):
        profile = build_profile("Blockchain-Based Voting System", None)
        judgment = judge_relevance(paper("A Machine Learning System for Data Analysis",
                                         "We use AI and machine learning to analyse data."), profile)
        self.assertEqual(judgment.category, IRRELEVANT)
        self.assertFalse(is_relevant(judgment))

    def test_paper_without_abstract_can_still_be_judged_by_title(self):
        profile = build_profile("Student Performance Prediction System", None)
        judgment = judge_relevance(paper("Predicting Student Academic Performance", None), profile)
        self.assertIn(judgment.category, (HIGH, MEDIUM))
        self.assertTrue(is_relevant(judgment))


if __name__ == "__main__":
    unittest.main()
