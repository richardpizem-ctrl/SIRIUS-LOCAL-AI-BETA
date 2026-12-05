"""Read-only classification of public snapshots plus idle-batch regressions."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from professor.content_quality import classify_content, is_step_block, professor_evidence_filter
from professor.technic_explanation import is_incomplete_target, protected_topics
from runtime5.TECHNIC import explore, topic_fact_inventory
from test_professor_idle_priority import fact, graph

ROOT = Path(__file__).resolve().parents[1]


class ContentQualityTests(unittest.TestCase):
    def test_lists_are_not_numeric_concepts(self):
        for text in ("1. Otvoriť dokument. 2. Uložiť kópiu.",
                     "Guide:\n1) Open the file\n2) Save a copy",
                     "- Open the file\n- Save a copy"):
            with self.subTest(text=text):
                self.assertTrue(is_step_block(text))
        for text in ("3.5 mm", "1. svetová vojna", "3. generation control",
                     "Version 1. Supported on Linux.", "2-propanol", "B12"):
            with self.subTest(text=text):
                self.assertFalse(is_step_block(text))

    def test_steps_field_and_free_text_are_reviewed_without_mutation(self):
        for lang, title, field, body in (
            ("SK", "uložiť dokument", "kroky", "1. Otvoriť dokument. 2. Uložiť kópiu."),
            ("EN", "save a document", "steps", "1. Open a file. 2. Save a copy."),
        ):
            with self.subTest(language=lang):
                kg = graph([title, body, "pump"], [])
                kg.entities[title]["attributes"][field] = ["A", "B"]
                kg.entities["pump"]["attributes"]["summary"] = body
                before = deepcopy(kg.entities)
                self.assertEqual(classify_content(kg, lang, protected={title}),
                                 {title: "procedure", body: "procedure"})
                self.assertEqual(kg.entities, before)

    def test_protected_or_independently_used_terms_stay_topics(self):
        label = "naturally occurring solid with a lattice"
        for extra in (
            [fact(label, "minerals", "belongs to")],
            [fact("salt", label, "is")],
            [fact("salt", label, "mentions")],
        ):
            kg = graph([label, "crystal", "salt"], [fact("crystal", label, "is"), *extra])
            self.assertNotIn(label, classify_content(kg, "EN"))
        kg = graph([label, "crystal"], [fact("crystal", label, "is")])
        self.assertNotIn(label, classify_content(kg, "EN", protected={label}))
        kg.entities[label]["attributes"]["definition"] = "Independent definition"
        self.assertNotIn(label, classify_content(kg, "EN"))
        kg = graph(["minerál", "kremeň"], [fact("kremeň", "minerál", "je")])
        self.assertNotIn("minerál", classify_content(kg, "SK"))

    def test_definitions_remain_evidence_but_procedures_do_not(self):
        for lang, subject, relation, label, procedure_rel in (
            ("SK", "metán", "je", "najjednoduchší uhľovodík", "postup"),
            ("EN", "methane", "is", "the simplest hydrocarbon", "procedure"),
        ):
            with self.subTest(language=lang):
                proc = "1. Open a document. 2. Save a copy."
                edges = [fact(subject, label, relation), fact(subject, proc, procedure_rel),
                         fact(proc, subject, "mentions"), fact(subject, "checklist", procedure_rel)]
                kg = graph([subject, label, proc, "checklist"], edges)
                types = classify_content(kg, lang)
                self.assertEqual(types, {label: "definition_only", proc: "procedure"})
                filt = professor_evidence_filter(types)
                inventory = topic_fact_inventory(kg, lang, lambda _: True, edge_filter=filt)
                result = explore(kg, subject, lang, exact_topic=True, edge_filter=filt)
                self.assertEqual(result["facts"], list(inventory[subject]))
                self.assertEqual([row["target"] for row in result["facts"]], [label])
                unfiltered = explore(kg, subject, lang, exact_topic=True)
                self.assertEqual(len(unfiltered["facts"]), len(edges))
                self.assertEqual(kg.relations, edges)

    def test_public_graphs_preserve_text_and_keep_real_topics(self):
        for lang, name, topics in (
            ("SK", "autosave_kg.json", ("rosa", "mars", "mesiac", "metán", "kyslík", "guanín")),
            ("EN", "autosave_kg_en.json", ("centrifugal pump", "lever", "lithosphere")),
        ):
            with self.subTest(language=lang):
                snapshot = (ROOT / name).read_bytes()
                raw = json.loads(snapshot)
                kg = SimpleNamespace(entities=raw["entities"], relations=raw["relations"])
                before = deepcopy(raw)
                content = classify_content(kg, lang, protected=protected_topics(kg, lang))
                for topic in topics:
                    self.assertIn(topic, kg.entities)
                    self.assertNotIn(topic, content)
                exact = (("najjednoduchší uhľovodík", "definition_only"),
                         ("prirodzené vesmírne teleso obiehajúce okolo zeme", "definition_only"),
                         ("štvrtá planéta slnečnej sústavy poradí slnka", "definition_only"),
                         ("opraviť elektriku", "procedure")) if lang == "SK" else (
                         ("the rigid outermost rocky shell of a terrestrial planet or natural satellite",
                          "definition_only"),)
                for key, kind in exact:
                    self.assertEqual(content[key], kind)
                target_ok = lambda label: not is_incomplete_target(label, lang)
                old_facts = topic_fact_inventory(kg, lang, target_ok)
                after = topic_fact_inventory(kg, lang, target_ok, edge_filter=professor_evidence_filter(content))
                definitions = {key for key, kind in content.items() if kind == "definition_only"}
                self.assertGreaterEqual(len(definitions & old_facts.keys()), 100)
                for key in definitions:
                    with self.subTest(definition=key):
                        self.assertEqual(after.get(key, ()), old_facts.get(key, ()))
                self.assertEqual(raw, before)
                self.assertEqual((ROOT / name).read_bytes(), snapshot)
