import unittest
from pathlib import Path

from rdflib import Graph, Literal, RDF, RDFS
from rdflib.namespace import SKOS

from fmea_csv_to_ttl import I14224, build_failure_mode_code_lookup


class FailureModeCodeLookupTests(unittest.TestCase):
    def test_bundled_and_migrated_appendix_b(self):
        experiment_dir = Path(__file__).resolve().parent
        for path in (
            experiment_dir / "i14224_appendixB.ttl",
            experiment_dir.parent.parent / "InDevelopment" / "i14224_appendixB.ttl",
        ):
            with self.subTest(path=path):
                lookup = build_failure_mode_code_lookup(Graph().parse(path, format="turtle"))
                self.assertEqual(lookup["AIR"], I14224.abnormal_instrument_reading)
                self.assertEqual(lookup["BRD"], I14224.breakdown)

    def test_code_type_uses_notation_not_label(self):
        graph = Graph()
        graph.add((I14224.example, RDF.type, I14224.FailureModeCode))
        graph.add((I14224.example, RDFS.label, Literal("WRONG")))
        graph.add((I14224.example, SKOS.notation, Literal(" air ")))
        lookup = build_failure_mode_code_lookup(graph)
        self.assertEqual(lookup, {"AIR": I14224.example})


if __name__ == "__main__":
    unittest.main()
