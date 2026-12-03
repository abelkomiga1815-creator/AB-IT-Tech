import unittest

from app.nlp.context import build_context
from app.relevance.classification import RelevanceCategory, classify_papers
from app.search.models import Paper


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


if __name__ == "__main__":
    unittest.main()
