import unittest
from collections import defaultdict
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, RDF, SKOS
from rdflib.namespace import OWL, SH


ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT = ROOT / "InDevelopment"
FILES = {
    "clause3": "i14224_skos_clause3.ttl",
    "appendix_a": "i14224_skos_appendixA.ttl",
    "appendix_b": "i14224_appendixB.ttl",
    "allowed": "i14224_appendixB_allowed_failure_modes.ttl",
    "shapes": "i14224_failure_mode_validation_shapes.ttl",
}
VOCAB = Namespace("https://iso14224.org/skos/")
RDL = Namespace("https://iso14224.org/ontology/rdl/")
EX = Namespace("https://example.org/test/")


def display(values):
    return "\n".join(sorted(str(value) for value in values))


class OntologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graphs = {
            name: Graph().parse(DEVELOPMENT / filename, format="turtle")
            for name, filename in FILES.items()
        }
        cls.combined = Graph()
        for graph in cls.graphs.values():
            cls.combined += graph

    def test_each_file_declares_one_ontology(self):
        for name, graph in self.graphs.items():
            with self.subTest(file=FILES[name]):
                self.assertEqual(len(set(graph.subjects(RDF.type, OWL.Ontology))), 1)

    def test_declared_imports_resolve_to_a_local_ontology(self):
        ontologies = set(self.combined.subjects(RDF.type, OWL.Ontology))
        unresolved = {
            f"{FILES[name]} imports {iri}"
            for name, graph in self.graphs.items()
            for iri in graph.objects(None, OWL.imports)
            if iri not in ontologies
        }
        self.assertFalse(unresolved, display(unresolved))

    def test_standalone_vocabularies_and_appendix_b_have_no_imports(self):
        for name in ("clause3", "appendix_a", "appendix_b"):
            with self.subTest(file=FILES[name]):
                self.assertEqual(list(self.graphs[name].objects(None, OWL.imports)), [])

    def test_preferred_labels_are_unique_per_language(self):
        labels = defaultdict(set)
        for subject, label in self.combined.subject_objects(SKOS.prefLabel):
            if isinstance(label, Literal) and label.language:
                labels[(subject, label.language.lower())].add(label)
        conflicts = {
            f"{subject} ({language}): {', '.join(sorted(map(str, values)))}"
            for (subject, language), values in labels.items()
            if len(values) > 1
        }
        self.assertFalse(conflicts, display(conflicts))

    def test_skos_label_properties_are_disjoint(self):
        conflicts = set()
        for subject, label in self.combined.subject_objects(SKOS.prefLabel):
            for other in (SKOS.altLabel, SKOS.hiddenLabel):
                if (subject, other, label) in self.combined:
                    conflicts.add(f"{subject}: {label!r} is both prefLabel and {other}")
        for subject, label in self.combined.subject_objects(SKOS.altLabel):
            if (subject, SKOS.hiddenLabel, label) in self.combined:
                conflicts.add(f"{subject}: {label!r} is both altLabel and hiddenLabel")
        self.assertFalse(conflicts, display(conflicts))

    def test_collection_members_and_broader_targets_are_declared(self):
        failures = set()
        for predicate in (SKOS.member, SKOS.broader):
            for subject, target in self.combined.subject_objects(predicate):
                types = {SKOS.Concept}
                if predicate == SKOS.member:
                    types.add(SKOS.Collection)
                if not any((target, RDF.type, kind) in self.combined for kind in types):
                    failures.add(f"{subject} {predicate} {target}")
        self.assertFalse(failures, display(failures))

    def test_clause3_collection_contains_all_clause3_concepts(self):
        graph = self.graphs["clause3"]
        concepts = set(graph.subjects(RDF.type, SKOS.Concept))
        members = set(graph.objects(VOCAB.Clause3TermsAndDefinitions, SKOS.member))
        self.assertSetEqual(concepts, members)

    def test_taxonomic_levels_collection_covers_levels_one_to_nine(self):
        graph = self.graphs["appendix_a"]
        members = set(graph.objects(VOCAB.TaxonomicLevels, SKOS.member))
        expected = {
            VOCAB.Industry, VOCAB.BusinessCategory, VOCAB.Installation,
            VOCAB.PlantOrUnit, VOCAB.SectionOrSystem, VOCAB.EquipmentUnit,
            VOCAB.SubUnit, VOCAB.ComponentOrMaintainableItem, VOCAB.Part,
        }
        self.assertSetEqual(members, expected)
        for number, concept in enumerate(
            (VOCAB.Industry, VOCAB.BusinessCategory, VOCAB.Installation,
             VOCAB.PlantOrUnit, VOCAB.SectionOrSystem, VOCAB.EquipmentUnit,
             VOCAB.SubUnit, VOCAB.ComponentOrMaintainableItem, VOCAB.Part), 1
        ):
            with self.subTest(concept=concept):
                self.assertIn(
                    (concept, VOCAB.taxonomicLevelNumber, Literal(f"Level {number}")),
                    graph,
                )

    def test_level_six_collection_matches_annotated_concepts(self):
        graph = self.graphs["appendix_a"]
        concepts = set(graph.subjects(VOCAB.taxonomicLevelNumber, Literal("Level 6")))
        members = set(graph.objects(VOCAB.TaxonomicLevel6Concepts, SKOS.member))
        self.assertSetEqual(concepts, members)

    def test_broader_hierarchy_has_no_cycles(self):
        cycles = {
            subject for subject in self.combined.subjects(SKOS.broader, None)
            if subject in self.combined.transitive_objects(subject, SKOS.broader)
            and any(
                subject in self.combined.transitive_objects(parent, SKOS.broader)
                for parent in self.combined.objects(subject, SKOS.broader)
            )
        }
        self.assertFalse(cycles, display(cycles))

    def test_allowed_mode_subjects_are_appendix_a_concepts(self):
        graph = self.graphs["allowed"]
        subjects = set(graph.subjects(RDL.hasAllowedFailureMode, None))
        self.assertTrue(subjects, "No allowed-failure-mode mappings found")
        missing = {
            subject for subject in subjects
            if (subject, RDF.type, SKOS.Concept) not in self.graphs["appendix_a"]
        }
        self.assertFalse(missing, display(missing))

    def test_allowed_modes_are_declared_appendix_b_codes(self):
        graph = self.graphs["allowed"]
        codes = set(graph.objects(None, RDL.hasAllowedFailureMode))
        self.assertTrue(codes, "No allowed-failure-mode codes found")
        missing = {
            code for code in codes
            if (code, RDF.type, RDL.FailureModeCode) not in self.graphs["appendix_b"]
        }
        self.assertFalse(missing, display(missing))

    def test_failure_mode_codes_have_unique_notations(self):
        graph = self.graphs["appendix_b"]
        codes = set(graph.subjects(RDF.type, RDL.FailureModeCode))
        self.assertTrue(codes, "No failure-mode codes found")
        notations = defaultdict(set)
        for code in codes:
            values = set(graph.objects(code, SKOS.notation))
            with self.subTest(code=code):
                self.assertEqual(len(values), 1)
            for value in values:
                notations[str(value).strip().upper()].add(code)
        duplicates = {
            notation: values for notation, values in notations.items()
            if len(values) > 1
        }
        self.assertFalse(duplicates, str(duplicates))

    def test_shapes_validate_allowed_disallowed_and_missing_equipment(self):
        appendix_b = self.graphs["appendix_b"]
        all_codes = set(appendix_b.subjects(RDF.type, RDL.FailureModeCode))
        allowed_code = RDL.abnormal_instrument_reading
        self.assertIn(allowed_code, all_codes)
        disallowed_codes = all_codes - {allowed_code}
        self.assertTrue(disallowed_codes, "Need a code not allowed for pumps")
        disallowed_code = sorted(disallowed_codes)[0]
        allowed_shape = RDL.FailureModeAllowedForEquipmentClassShape
        class_shape = RDL.FailureModeRecordHasEquipmentClassShape
        scenarios = (
            ("allowed_class", VOCAB.PumpClass, allowed_code, False, None),
            ("disallowed_class", VOCAB.PumpClass, disallowed_code, False, allowed_shape),
            ("allowed_subtype", VOCAB.CentrifugalPump, allowed_code, False, None),
            ("disallowed_subtype", VOCAB.CentrifugalPump, disallowed_code, False, allowed_shape),
            ("allowed_equipment", VOCAB.PumpClass, allowed_code, True, None),
            ("disallowed_equipment", VOCAB.PumpClass, disallowed_code, True, allowed_shape),
            ("missing_class", None, allowed_code, False, class_shape),
            ("unknown_class", EX.UnknownClass, allowed_code, False, class_shape),
        )
        self.assertIn(
            (VOCAB.CentrifugalPump, SKOS.broader, VOCAB.PumpClass),
            self.combined,
        )
        for name, equipment_class, code, use_equipment, expected_shape in scenarios:
            with self.subTest(scenario=name):
                data = Graph()
                for graph in (
                    self.graphs["clause3"], self.graphs["appendix_a"], appendix_b
                ):
                    data += graph
                data.add((VOCAB.PumpClass, RDL.hasAllowedFailureMode, allowed_code))
                data.add((EX.record, RDL.hasFailureMode, code))
                if equipment_class is not None:
                    if use_equipment:
                        data.add((EX.record, RDL.hasFailedEquipment, EX.equipment))
                        data.add((EX.equipment, RDF.type, equipment_class))
                    else:
                        data.add((EX.record, RDL.hasEquipmentClass, equipment_class))
                conforms, report, text = validate(
                    data, shacl_graph=self.graphs["shapes"],
                    inference="none", do_owl_imports=False,
                )
                self.assertEqual(conforms, expected_shape is None, text)
                if expected_shape is not None:
                    results = set(report.subjects(SH.focusNode, EX.record))
                    self.assertTrue(
                        any(
                            (result, SH.sourceShape, expected_shape) in report
                            for result in results
                        ),
                        text,
                    )


if __name__ == "__main__":
    unittest.main()