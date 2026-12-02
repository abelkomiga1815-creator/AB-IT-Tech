import unittest

from app.search.parsing import (normalize_doi, parse_crossref, parse_doaj, parse_core,
                                parse_openalex, parse_arxml, parse_semantic_scholar,
                                reconstruct_abstract)

OPENALEX = {"results": [
    {"id": "https://openalex.org/W1", "display_name": "Deep learning for crop disease", "publication_year": 2021,
     "doi": "https://doi.org/10.1000/ABC", "cited_by_count": 42,
     "abstract_inverted_index": {"Crops": [0], "suffer": [1], "from": [2], "disease": [3, 5], "and": [4], "pests": [6]},
     "authorships": [{"author": {"display_name": "A. Author"}}, {"author": {"display_name": "B. Writer"}}],
     "primary_location": {"source": {"display_name": "Journal of Crops"}}},
    {"id": "https://openalex.org/W2", "display_name": "No doi, no abstract", "publication_year": None,
     "doi": None, "abstract_inverted_index": None, "authorships": [], "primary_location": None},
    {"id": "https://openalex.org/W3", "display_name": None, "title": None},
]}

CROSSREF = {"message": {"items": [
    {"DOI": "10.5555/XYZ", "title": ["Leaf image <i>classification</i>"], "issued": {"date-parts": [[2019, 5]]},
     "abstract": "<jats:p>Abstract Classifying &amp; counting leaves.</jats:p>",
     "author": [{"given": "Ann", "family": "Lee"}, {"family": "Solo"}], "container-title": ["Plant Journal"],
     "is-referenced-by-count": 7, "URL": "http://dx.doi.org/10.5555/XYZ"},
    {"DOI": "10.1/notitle", "title": []},
]}}

SEMANTIC = {"data": [
    {"title": "Mobile plant diagnosis", "abstract": "A mobile tool.", "year": 2020, "venue": "",
     "authors": [{"name": "C. Coder"}, {"name": None}], "externalIds": {"DOI": "10.7/Mobile"},
     "citationCount": 3, "url": "https://www.semanticscholar.org/paper/abc"},
    {"title": "  ", "year": 2020},
]}


class ParsingTests(unittest.TestCase):
    def test_openalex_inverted_index_becomes_text_in_order(self):
        self.assertEqual(reconstruct_abstract({"b": [1], "a": [0], "c": [2, 3]}), "a b c c")
        self.assertIsNone(reconstruct_abstract(None))
        self.assertIsNone(reconstruct_abstract({}))

    def test_openalex_papers(self):
        papers = parse_openalex(OPENALEX)
        self.assertEqual([p.title for p in papers], ["Deep learning for crop disease", "No doi, no abstract"])
        first = papers[0]
        self.assertEqual(first.doi, "10.1000/abc")
        self.assertEqual(first.url, "https://doi.org/10.1000/abc")
        self.assertEqual(first.abstract, "Crops suffer from disease and disease pests")
        self.assertEqual(first.authors, ("A. Author", "B. Writer"))
        self.assertEqual((first.year, first.venue, first.citation_count, first.sources),
                         (2021, "Journal of Crops", 42, ("openalex",)))
        second = papers[1]
        self.assertIsNone(second.doi)
        self.assertIsNone(second.abstract)
        self.assertEqual(second.url, "https://openalex.org/W2")
        self.assertFalse(second.has_abstract)

    def test_crossref_strips_markup_and_the_word_abstract(self):
        papers = parse_crossref(CROSSREF)
        self.assertEqual(len(papers), 1)
        paper = papers[0]
        self.assertEqual(paper.title, "Leaf image classification")
        self.assertEqual(paper.abstract, "Classifying & counting leaves.")
        self.assertEqual((paper.year, paper.doi, paper.venue, paper.citation_count),
                         (2019, "10.5555/xyz", "Plant Journal", 7))
        self.assertEqual(paper.authors, ("Ann Lee", "Solo"))
        self.assertEqual(paper.url, "https://doi.org/10.5555/xyz")

    def test_semantic_scholar_papers(self):
        papers = parse_semantic_scholar(SEMANTIC)
        self.assertEqual(len(papers), 1)
        paper = papers[0]
        self.assertEqual((paper.title, paper.doi, paper.year, paper.citation_count), ("Mobile plant diagnosis", "10.7/mobile", 2020, 3))
        self.assertEqual(paper.authors, ("C. Coder",))
        self.assertIsNone(paper.venue)
        self.assertEqual(paper.url, "https://www.semanticscholar.org/paper/abc")

    def test_garbage_input_gives_no_papers_instead_of_errors(self):
        for parse in (parse_openalex, parse_crossref, parse_semantic_scholar):
            self.assertEqual(parse(None), [])
            self.assertEqual(parse({}), [])
            self.assertEqual(parse({"results": None, "message": None, "data": None}), [])

    def test_doi_normalisation(self):
        self.assertEqual(normalize_doi("https://doi.org/10.1/ABC "), "10.1/abc")
        self.assertEqual(normalize_doi("http://dx.doi.org/10.1/x"), "10.1/x")
        self.assertIsNone(normalize_doi(""))
        self.assertIsNone(normalize_doi(None))


class ArxmlParsingTests(unittest.TestCase):
    ARXML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <title>Machine learning for student performance prediction</title>
    <summary>We predict student performance using attendance and academic records.</summary>
    <published>2024-01-15T00:00:00Z</published>
    <author><name>A. Researcher</name></author>
    <id>http://arxiv.org/abs/2401.12345</id>
    <arxiv:doi>10.48550/arXiv.2401.12345</arxiv:doi>
  </entry>
  <entry>
    <title>No abstract entry</title>
    <author><name>B. Writer</name></author>
    <id>http://arxiv.org/abs/2401.99999</id>
  </entry>
</feed>"""

    def test_arxml_parses_entries(self):
        papers = parse_arxml(self.ARXML)
        self.assertEqual(len(papers), 2)
        first = papers[0]
        self.assertEqual(first.title, "Machine learning for student performance prediction")
        self.assertEqual(first.abstract, "We predict student performance using attendance and academic records.")
        self.assertEqual(first.year, 2024)
        self.assertEqual(first.doi, "10.48550/arxiv.2401.12345")
        self.assertEqual(first.authors, ("A. Researcher",))
        self.assertTrue(first.has_abstract)
        second = papers[1]
        self.assertEqual(second.title, "No abstract entry")
        self.assertIsNone(second.abstract)
        self.assertFalse(second.has_abstract)

    def test_arxml_empty_or_invalid(self):
        self.assertEqual(parse_arxml(None), [])
        self.assertEqual(parse_arxml("not xml"), [])


class DoajParsingTests(unittest.TestCase):
    DOAJ = {
        "results": [
            {
                "bibjson": {
                    "title": "Open access student performance study",
                    "abstract": "An open access study of student performance using machine learning.",
                    "year": 2023,
                    "author": [{"name": "Open Author"}],
                    "journal": {"title": "Journal of Open Research"},
                    "identifier": [{"type": "doi", "id": "https://doi.org/10.5555/OPEN1"}],
                    "link": [{"url": "https://doaj.org/article/123"}],
                }
            },
            {
                "bibjson": {
                    "title": "Minimal entry",
                    "author": [],
                }
            },
        ]
    }

    def test_doaj_parses_results(self):
        papers = parse_doaj(self.DOAJ)
        self.assertEqual(len(papers), 2)
        first = papers[0]
        self.assertEqual(first.title, "Open access student performance study")
        self.assertEqual(first.year, 2023)
        self.assertEqual(first.authors, ("Open Author",))
        self.assertEqual(first.doi, "10.5555/open1")
        self.assertEqual(first.url, "https://doaj.org/article/123")
        self.assertTrue(first.has_abstract)
        second = papers[1]
        self.assertEqual(second.title, "Minimal entry")
        self.assertEqual(second.authors, ())
        self.assertFalse(second.has_abstract)

    def test_doaj_empty(self):
        self.assertEqual(parse_doaj(None), [])
        self.assertEqual(parse_doaj({}), [])


class CoreParsingTests(unittest.TestCase):
    CORE = {
        "results": [
            {
                "title": "CORE student performance work",
                "abstract": "A CORE-indexed work on predicting student performance.",
                "yearPublished": 2022,
                "authors": ["Core Author One", "Core Author Two"],
                "publisher": "CORE Repository",
                "doi": "10.7777/CORE1",
                "downloadUrl": "https://core.ac.uk/download/123",
            },
            {
                "title": "Minimal CORE entry",
            },
        ]
    }

    def test_core_parses_results(self):
        papers = parse_core(self.CORE)
        self.assertEqual(len(papers), 2)
        first = papers[0]
        self.assertEqual(first.title, "CORE student performance work")
        self.assertEqual(first.year, 2022)
        self.assertEqual(first.authors, ("Core Author One", "Core Author Two"))
        self.assertEqual(first.venue, "CORE Repository")
        self.assertEqual(first.doi, "10.7777/core1")
        self.assertEqual(first.url, "https://core.ac.uk/download/123")
        self.assertTrue(first.has_abstract)
        second = papers[1]
        self.assertEqual(second.title, "Minimal CORE entry")
        self.assertFalse(second.has_abstract)

    def test_core_empty(self):
        self.assertEqual(parse_core(None), [])
        self.assertEqual(parse_core({}), [])


if __name__ == "__main__":
    unittest.main()
