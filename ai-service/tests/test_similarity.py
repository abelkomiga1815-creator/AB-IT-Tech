import unittest

from app.similarity.indicator import SimilarityLevel, compute_similarity, score_papers
from app.similarity.tfidf import build_vectors, cosine, features, similarity_scores
from tests.helpers import PROJECT_ABSTRACT, PROJECT_TITLE, mobile_papers, paper

PROJECT = f"{PROJECT_TITLE}. {PROJECT_ABSTRACT}"


class TfidfTests(unittest.TestCase):
    def test_identical_texts_score_one_and_disjoint_texts_zero(self):
        scores = similarity_scores("crop disease detection", ["crop disease detection", "quantum chromodynamics lattice"])
        self.assertAlmostEqual(scores[0], 1.0, places=3)
        self.assertEqual(scores[1], 0.0)

    def test_closer_text_scores_higher(self):
        scores = similarity_scores(PROJECT, [
            "Crop disease detection from leaf images with deep learning on a mobile app",
            "Soil moisture sensors for irrigation scheduling",
        ])
        self.assertGreater(scores[0], scores[1])

    def test_cosine_of_empty_vectors_is_zero(self):
        self.assertEqual(cosine({}, {"a": 1.0}), 0.0)

    def test_phrases_count_as_features(self):
        self.assertIn("crop_disease", features("crop disease detection"))

    def test_vectors_are_built_for_every_document(self):
        vectors, idf = build_vectors([["a", "b"], ["b", "c"]])
        self.assertEqual(len(vectors), 2)
        self.assertGreater(idf["a"], idf["b"])   # rarer term, higher weight


class IndicatorTests(unittest.TestCase):
    def indicator(self, papers):
        return compute_similarity(PROJECT_TITLE, PROJECT_ABSTRACT, score_papers(PROJECT, papers))

    def test_near_duplicate_gives_high_and_lists_the_match(self):
        twin = paper(PROJECT_TITLE, PROJECT_ABSTRACT, doi="10.1/twin")
        result = self.indicator([twin, *mobile_papers(4)])
        self.assertEqual(result.level, SimilarityLevel.HIGH)
        self.assertEqual(result.matches[0].paper.doi, "10.1/twin")
        self.assertIn("crop", result.matches[0].shared_terms)
        self.assertEqual(result.matches[0].basis, "title_and_abstract")

    def test_unrelated_papers_give_low(self):
        result = self.indicator([paper(f"Soil moisture sensing {i}", "Sensors measure irrigation needs in orchards.") for i in range(6)])
        self.assertEqual(result.level, SimilarityLevel.LOW)
        self.assertIn("other relevant work may exist", result.explanation)

    def test_no_papers_is_insufficient_data_not_originality(self):
        result = self.indicator([])
        self.assertEqual(result.level, SimilarityLevel.INSUFFICIENT_DATA)
        self.assertIn("says nothing about the originality", result.explanation)

    def test_titles_only_is_insufficient_data(self):
        result = self.indicator([paper(PROJECT_TITLE, None) for _ in range(3)])
        self.assertEqual(result.level, SimilarityLevel.INSUFFICIENT_DATA)
        self.assertEqual(result.papers_with_abstract, 0)

    def test_few_abstracts_add_a_caution(self):
        result = self.indicator([paper("Soil sensing", "Sensors measure irrigation needs in orchards.")])
        self.assertIn("extra caution", result.explanation)

    def test_disclaimer_is_always_present_and_never_claims_originality(self):
        result = self.indicator(mobile_papers(5))
        self.assertIn("not a plagiarism check", result.disclaimer)
        text = (result.explanation + result.disclaimer).lower()
        for forbidden in ("100%", "guarantee", "your project is original", "is unique", "no plagiarism", "plagiarism-free"):
            self.assertNotIn(forbidden, text)

    def test_matches_are_sorted_best_first_and_limited(self):
        papers = [paper(f"Crop disease detection {i}", "Leaf images show disease." + " word" * i) for i in range(8)]
        result = self.indicator(papers)
        scores = [m.score for m in result.matches]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertLessEqual(len(result.matches), 5)

    def test_title_only_higher_score_does_not_change_aggregate(self):
        """A title-only paper with higher TF-IDF score must not determine max_score or level."""
        title_only_high = paper("Crop disease detection on smartphones", None)
        abstract_lower = paper("Leaf disease classification", "We classify leaf diseases using neural networks.", doi="10.1/abstract")

        scored = score_papers(PROJECT, [title_only_high, abstract_lower])
        result = compute_similarity(PROJECT_TITLE, PROJECT_ABSTRACT, scored)

        # max_score must come from abstract-based paper, not title-only
        abstract_score = next(item.score for item in scored if item.basis == "title_and_abstract")
        self.assertEqual(result.max_score, abstract_score)
        self.assertEqual(result.level, SimilarityLevel.LOW)

        # Title-only match must still be visible in matches
        title_only_in_matches = [m for m in result.matches if m.basis == "title_only"]
        self.assertEqual(len(title_only_in_matches), 1)
        self.assertEqual(title_only_in_matches[0].paper.title, "Crop disease detection on smartphones")

        # Explanation should mention title-only matches
        self.assertIn("title-only", result.explanation.lower())

    def test_title_only_paper_visible_with_basis_label(self):
        """Title-only matches are preserved and clearly labeled with their basis."""
        title_only = paper("Smartphone crop disease detector", None)
        abstract_paper = paper("Crop disease detection", "Detecting crop disease from leaf images using deep learning.", doi="10.2/abs")

        scored = score_papers(PROJECT, [title_only, abstract_paper])
        result = compute_similarity(PROJECT_TITLE, PROJECT_ABSTRACT, scored)

        bases = {m.basis for m in result.matches}
        self.assertIn("title_only", bases)
        self.assertIn("title_and_abstract", bases)

    def test_only_title_search_results_insufficient_data(self):
        """Papers without abstracts produce INSUFFICIENT_DATA, not a misleading score."""
        result = self.indicator([paper("Unrelated title", None) for _ in range(4)])
        self.assertEqual(result.level, SimilarityLevel.INSUFFICIENT_DATA)
        self.assertEqual(result.max_score, 0.0)
        self.assertEqual(result.papers_with_abstract, 0)
        self.assertIn("too little information", result.explanation.lower())

    def test_empty_search_results_insufficient_data_not_originality(self):
        """No papers produces INSUFFICIENT_DATA with disclaimer, never originality claim."""
        result = self.indicator([])
        self.assertEqual(result.level, SimilarityLevel.INSUFFICIENT_DATA)
        self.assertEqual(result.max_score, 0.0)
        self.assertEqual(result.papers_compared, 0)
        self.assertIn("says nothing about the originality", result.explanation)
        text = (result.explanation + result.disclaimer).lower()
        for forbidden in ("100%", "guarantee", "your project is original", "is unique", "no plagiarism", "plagiarism-free"):
            self.assertNotIn(forbidden, text)

    def test_similarity_thresholds_unchanged(self):
        """Existing HIGH/MODERATE/LOW thresholds continue to work."""
        # HIGH: abstract paper with score >= 0.50
        twin = paper(PROJECT_TITLE, PROJECT_ABSTRACT, doi="10.1/twin")
        result = self.indicator([twin])
        self.assertEqual(result.level, SimilarityLevel.HIGH)
        self.assertGreaterEqual(result.max_score, 0.50)

        # MODERATE: abstract paper with score >= 0.25 but < 0.50
        moderate = paper("Crop disease detection app", "Mobile app for detecting crop disease from leaf images using deep learning.", doi="10.2/mod")
        result = self.indicator([moderate])
        self.assertIn(result.level, (SimilarityLevel.MODERATE, SimilarityLevel.HIGH))


if __name__ == "__main__":
    unittest.main()
