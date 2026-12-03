import unittest

from app.nlp.context import build_context
from app.relevance.classification import RelevanceCategory, classify_papers
from app.search.models import Paper
from app.novelty.assessment import assess_novelty


CONCRETE_TITLE = "Automated Temperature Regulation in Concrete Curing"
CONCRETE_DESCRIPTION = (
    "The system should automatically regulate concrete curing temperature "
    "using sensors and control methods without manual intervention."
)


def paper(title: str, abstract: str | None, doi: str) -> Paper:
    return Paper(
        title=title,
        sources=("openalex",),
        abstract=abstract,
        year=2024,
        doi=doi,
        authors=("Researcher",),
    )


class ConcreteCuringClassificationTests(unittest.TestCase):
    def setUp(self):
        self.context = build_context(CONCRETE_TITLE, CONCRETE_DESCRIPTION)

    def test_microwave_pid_control_is_direct(self):
        item = paper(
            "Microwave System for Accelerated Curing of Concrete Repair",
            "A PID-based control system automatically regulates microwave power "
            "and concrete curing temperature using feedback sensors.",
            "10.1/microwave",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)

    def test_co2_curing_temperature_monitoring_is_partial(self):
        item = paper(
            "Pilot-Scale Controlled CO2 Curing System",
            "The concrete specimens are monitored for temperature and CO2 "
            "concentration, but the study does not implement automatic temperature regulation.",
            "10.1/co2",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.PARTIALLY_RELEVANT)

    def test_crack_monitoring_is_not_direct(self):
        item = paper(
            "Intelligent Automated Monitoring and Curing System",
            "Embedded sensors monitor cracks and concrete temperature. "
            "Correlation of internal and ambient temperature is analysed.",
            "10.1/cracks",
        )
        result = classify_papers([item], self.context)[0]
        self.assertNotEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)

    def test_direct_electric_curing_is_partial(self):
        item = paper(
            "Direct electric curing of mortar and concrete",
            "Electric heating provides curing heat. Temperature is measured "
            "during the process, but no closed-loop regulation is described.",
            "10.1/electric",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.PARTIALLY_RELEVANT)

    def test_bus_bay_construction_is_not_relevant(self):
        item = paper(
            "Automating the construction of bus bays with reinforced concrete",
            "Robotic equipment automates placement and assembly for bus-bay construction.",
            "10.1/busbay",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.NOT_RELEVANT)

    def test_title_only_never_becomes_direct(self):
        item = paper(
            "Temperature-controlled curing chamber for concrete",
            None,
            "10.1/title",
        )
        result = classify_papers([item], self.context)[0]
        self.assertNotEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)
        self.assertEqual(result.basis, "title_only")
        self.assertEqual(result.evidence_level, "title_only")
        self.assertEqual(result.evidence_provenance.evidence_level, "title_only")

    def test_satellite_cryocooler_is_not_direct_and_has_transfer_limitations(self):
        item = paper(
            "Cold-Tip Temperature Control of Space-borne Satellite Stirling Cryocooler",
            "A PID feedback controller regulates cryocooler temperature in a satellite.",
            "10.1/cryocooler",
        )
        result = classify_papers([item], self.context)[0]
        self.assertNotEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)
        self.assertIn(result.category, (RelevanceCategory.PARTIALLY_RELEVANT, RelevanceCategory.NOT_RELEVANT))
        self.assertIn("limitation", result.technical_transferability.limitations.lower())

    def test_tire_sulphation_is_not_direct(self):
        item = paper(
            "Solid tire sulphation control system based on PLC and fuzzy adaptive PID",
            "A PLC and adaptive PID algorithm controls tyre sulphation temperature.",
            "10.1/tire",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.PARTIALLY_RELEVANT)
        self.assertIn("adaptive pid", result.technical_transferability.explanation.lower())

    def test_satellite_cryocooler_is_not_relevant_for_concrete_curing(self):
        item = paper(
            "Cold-Tip Temperature Control of Space-borne Satellite Stirling Cryocooler",
            "A cryocooler temperature control system uses feedback PID regulation.",
            "10.1/satellite",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.NOT_RELEVANT)

    def test_temperature_matched_microcomputer_control_is_direct(self):
        item = paper(
            "A temperature-matched curing system controlled by microcomputer",
            "A microcomputer controls the apparatus to reproduce a concrete specimen "
            "temperature cycle in a curing tank and regulate curing temperature.",
            "10.1/temp-matched",
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.category, RelevanceCategory.DIRECTLY_RELEVANT)

    def test_full_text_available_but_unanalyzed_is_not_full_text_analyzed(self):
        item = Paper(
            title="Concrete curing temperature control",
            sources=("openalex",),
            abstract="An abstract is available.",
            full_text_url="https://example.org/paper.pdf",
            full_text_analyzed=False,
        )
        result = classify_papers([item], self.context)[0]
        self.assertEqual(result.evidence_level, "full_text_available")
        self.assertEqual(result.evidence_provenance.extraction_status, "abstract_available")

    def test_novelty_assessment_is_independent_from_similarity(self):
        direct = classify_papers([
            paper(
                "Microwave concrete curing with PID temperature control",
                "PID control automatically regulates curing temperature.",
                "10.1/novel",
            )
        ], self.context)[0]
        assessment = assess_novelty(self.context, [direct])
        self.assertEqual(assessment.is_numerical_score, False)
        self.assertEqual(len(assessment.dimensions), 6)
        self.assertIn(assessment.evidence_status, ("limited", "comparative"))

    def test_query_terms_are_not_presented_as_paper_evidence(self):
        item = paper(
            "Unrelated bus-bay construction",
            "Robots place and assemble reinforced concrete components.",
            "10.1/evidence",
        )
        result = classify_papers([item], self.context)[0]
        self.assertFalse(
            any(term in ("automated temperature regulation", "pid temperature control")
                for term in result.evidence_terms)
        )


if __name__ == "__main__":
    unittest.main()
