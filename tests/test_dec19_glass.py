
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixture

CASES = (
    ("sk", "Čo je sklo?", "amorfná", "corning.com"),
    ("en", "What is glass?", "amorphous", "corning.com"),
    ("sk", "Z čoho sa vyrába sklo?", "vápenca", "corning.com"),
    ("en", "What is glass made from?", "limestone", "corning.com"),
    ("sk", "Aké suroviny sa používajú na výrobu bežného sodnovápenatého skla?", "vápenca", "corning.com"),
    ("en", "What raw materials are used to make ordinary soda-lime glass?", "limestone", "corning.com"),
    ("sk", "Aké oxidy obsahuje hotové sklo typu float?", "Na₂O", "pilkington.com"),
    ("en", "Which oxides does finished float glass contain?", "Na₂O", "pilkington.com"),
)

class GlassAspects(TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_scoped_glass_answers(self):
        for lang, query, expected, source in CASES:
            with self.subTest(query=query):
                result = self.fx.ask(query, lang)
                self.assertIn(expected, result["message"])
                self.assertIn(source, result.get("source_details", ""))
                self.assertEqual("audited", result["audit_trace"]["verdict"])
        self.assertFalse(self.fx.calls)

    def test_glass_finished_oxides_are_not_input_materials(self):
        read = Path.read_text

        def without_batch(path, *args, **kwargs):
            body = read(path, *args, **kwargs)
            if path.name != "question_aspects_v1.json":
                return body
            pack = json.loads(body)
            for lang, topic in (("SK","sklo typu float"), ("EN","float glass")):
                del pack["languages"][lang][topic]["attributes"]["materials"]
            return json.dumps(pack)

        with patch.object(Path, "read_text", without_batch):
            for lang, material, oxide in (
                ("sk", "Z čoho sa vyrába sklo typu float?", "Aké oxidy obsahuje sklo typu float?"),
                ("en", "What is float glass made from?", "Which oxides does float glass contain?"),
            ):
                with self.subTest(lang=lang):
                    result = self.fx.ask(material,lang)
                    self.assertTrue(result.get("knowledge_gap"), result)
                    self.assertNotIn("Na₂O", result["message"])
                    self.assertIn("Na₂O", self.fx.ask(oxide,lang)["message"])
        self.assertFalse(self.fx.calls)

    def test_other_material_uses_same_route(self):
        for lang, topic, text, query in (
            ("sk", "drevená stolička", "smrekové drevo", "Aké suroviny sa používajú na výrobu drevenej stoličky?"),
            ("en", "wooden chair", "spruce wood", "What raw materials are used to make a wooden chair?"),
        ):
            graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
            graph.add_entity(topic, {"materials":{"text":text,"origin":"Fixture","source_url":"https://example.org/material"}})
            result = self.fx.ask(query,lang)
            self.assertEqual("audited",result["audit_trace"]["verdict"])
            self.assertIn(text,result["message"])
        self.assertFalse(self.fx.calls)
