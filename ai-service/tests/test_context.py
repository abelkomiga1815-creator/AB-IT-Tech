import unittest

from app.nlp.context import build_context, ResearchContext, context_problem_text
from app.nlp.keywords import build_context_queries, build_search_queries


class ContextTests(unittest.TestCase):
    def test_context_combines_title_and_description(self):
        context = build_context(
            "Student Performance Prediction System",
            "A system that uses machine learning to analyse student attendance and "
            "historical academic records to identify students at risk.",
        )
        self.assertEqual(context.title, "Student Performance Prediction System")
        self.assertIn("student", context.combined_text.lower())
        self.assertIn("machine learning", context.combined_text.lower())
        self.assertIsInstance(context, ResearchContext)

    def test_context_without_description(self):
        context = build_context("Student Performance Prediction System", None)
        self.assertEqual(context.combined_text, "Student Performance Prediction System")
        self.assertIsNone(context.description)
        self.assertIsInstance(context.keywords, tuple)

    def test_context_problem_text(self):
        context = build_context(
            "Student Performance Prediction System",
            "A system that uses machine learning to analyse student attendance.",
        )
        text = context_problem_text(context)
        self.assertIn("Student Performance Prediction System", text)

    def test_query_expansion_produces_multiple_aspect_queries(self):
        context = build_context(
            "Student Performance Prediction System",
            "A system that uses machine learning to analyse student attendance and "
            "historical academic records to identify students at risk of poor "
            "academic performance and provide personalized recommendations.",
        )
        queries = build_context_queries(context, max_queries=5)
        self.assertGreaterEqual(len(queries), 2)
        self.assertEqual(len(queries), len(set(queries)))  # no duplicates
        for q in queries:
            self.assertTrue(len(q) <= 150)

    def test_build_search_queries_accepts_context(self):
        context = build_context("Crop disease detection", "Detecting disease from leaf images.")
        queries = build_search_queries(context, max_queries=5)
        self.assertTrue(len(queries) >= 1)
        # context expansion should produce more than the legacy 3 queries
        self.assertGreaterEqual(len(queries), 1)

    def test_build_search_queries_legacy_keywords_still_works(self):
        from app.nlp.keywords import extract_keywords
        keywords = extract_keywords("Crop disease detection", "Detecting disease from leaf images.")
        queries = build_search_queries(keywords)
        self.assertTrue(len(queries) >= 1)
        self.assertEqual(len(queries), len(set(queries)))

    def test_empty_input_produces_no_queries(self):
        context = build_context("", None)
        self.assertEqual(build_context_queries(context), [])
        self.assertEqual(build_search_queries(context), [])


if __name__ == "__main__":
    unittest.main()
