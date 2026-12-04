import unittest

from app.innovation.generator import generate_innovation_discovery


class InnovationDiscoveryTests(unittest.TestCase):
    def test_concrete_context_generates_platform_specific_queries(self):
        result = generate_innovation_discovery(
            "Automated Temperature Regulation in Concrete Curing",
            "The temperature in concrete curing chambers should be regulated automatically without manual intervention.",
        )
        data = result.platforms
        self.assertEqual(set(data), {"youtube", "tiktok", "instagram", "facebook", "github"})
        self.assertIn("concrete curing", data["youtube"].search_queries[0].query)
        self.assertTrue(all(q.angle and q.reason for p in data.values() for q in p.search_queries))
        github_text = " ".join(q.query for q in data["github"].search_queries).lower()
        self.assertIn("control", github_text)
        self.assertEqual(result.metadata["externalDiscoveryPerformed"], False)

    def test_missing_description_keeps_context_limited(self):
        result = generate_innovation_discovery("Smart Irrigation System", None)
        self.assertFalse(result.metadata["descriptionProvided"])
        self.assertTrue(all(p.search_queries for p in result.platforms.values()))

    def test_duplicate_queries_are_removed(self):
        result = generate_innovation_discovery(
            "Automated Temperature Regulation in Chick Keeping",
            "Temperature in chick cages should be controlled automatically.",
        )
        for platform in result.platforms.values():
            queries = [q.query.lower().strip() for q in platform.search_queries]
            self.assertEqual(len(queries), len(set(queries)))

    def test_tiktok_and_instagram_have_separate_hashtags(self):
        result = generate_innovation_discovery(
            "Smart Irrigation System",
            "Monitor soil moisture and control water automatically.",
        )
        self.assertTrue(result.platforms["tiktok"].hashtags)
        self.assertTrue(result.platforms["instagram"].hashtags)
        self.assertNotEqual(
            result.platforms["tiktok"].search_url,
            result.platforms["instagram"].search_url,
        )

    def test_supported_platform_urls_are_encoded(self):
        result = generate_innovation_discovery(
            "Smart Irrigation System",
            "Soil moisture sensors and automatic water control.",
        )
        for platform in ("youtube", "tiktok", "instagram", "facebook", "github"):
            url = result.platforms[platform].search_url
            self.assertTrue(url.startswith("http"))
            self.assertNotIn(" ", url)

    def test_generation_does_not_invent_specific_unsupported_language(self):
        result = generate_innovation_discovery(
            "Smart Irrigation System",
            "Monitor soil moisture and control water automatically.",
        )
        github_text = " ".join(q.query for q in result.platforms["github"].search_queries).lower()
        self.assertNotIn("language:", github_text)


if __name__ == "__main__":
    unittest.main()
