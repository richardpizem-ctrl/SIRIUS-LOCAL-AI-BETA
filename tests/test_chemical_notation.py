"""Chemical notation is bound to an existing audited definition, not an alias edge."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from inspektor_general.documented_names import lookup, resolve
from runtime5.runtime_core_5 import RuntimeCore


ASPECT = ("what", "definition")
PUBCHEM_WATER = "https://pubchem.ncbi.nlm.nih.gov/compound/962"


class ChemicalNotationTests(unittest.TestCase):
    def test_exact_case_and_subscript_translation(self):
        for language, water, cobalt, monoxide in (
            ("SK", "voda", "kobalt", "oxid uhoľnatý"),
            ("EN", "water", "cobalt", "carbon monoxide"),
        ):
            for notation in ("H2O", "H₂O"):
                with self.subTest(language=language, notation=notation):
                    row = lookup(notation, language, ASPECT)
                    self.assertEqual(row.canonical, water)
                    self.assertEqual(row.source_url, PUBCHEM_WATER)
            self.assertEqual(lookup("Co", language, ASPECT).canonical, cobalt)
            self.assertEqual(lookup("CO", language, ASPECT).canonical, monoxide)
            for unsafe in ("H2o", "h2o", "H2О", "Ｈ２Ｏ", "H₂O₂", "co", "cO"):
                self.assertIsNone(lookup(unsafe, language, ASPECT))
            self.assertIsNone(lookup("H2O", language, ("what", "use")))

    def test_refuses_conflicting_entity_or_graph_alias(self):
        row = lookup("H₂O", "SK", ASPECT)
        self.assertEqual(resolve(row, "H₂O", {}, []), (None, "missing"))
        self.assertEqual(resolve(row, "H₂O", {"voda": {}, "H2O": {}}, []), (None, "conflict"))
        self.assertEqual(resolve(row, "H₂O", {"voda": {}}, [
            {"source": "H2O", "relation": "alias", "target": "ľad"}]), (None, "conflict"))

    def test_real_runtime_returns_same_audited_water_without_writes_or_network(self):
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(redirect_stdout(StringIO()))
            stack.enter_context(patch("sirius_paths.DATA_ROOT", root))
            stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("network")))
            stack.enter_context(patch("socket.getaddrinfo", side_effect=AssertionError("DNS")))
            with patch.object(RuntimeCore, "_safe_autoload_graph", lambda *args: None):
                app = RuntimeCore()
            before = (len(app.kg_sk.entities), len(app.kg_en.entities))
            for lang, name, prefix in (("SK", "voda", "CO JE "), ("EN", "water", "What is ")):
                def ask(text):
                    return app.process({"input": text, "language": lang, "channel": "cli"})
                control = ask(prefix + name + "?")
                for phrase in (prefix + "H2O?", prefix + "H₂O?", "H2O", "H₂O"):
                    with self.subTest(phrase=phrase, language=lang):
                        got = ask(phrase)
                        self.assertEqual(got["entity"], name)
                        self.assertEqual(got["status"], "OK")
                        trace = got["audit_trace"]
                        self.assertEqual(trace["verdict"], "audited")
                        self.assertEqual(trace["evidence"], control["audit_trace"]["evidence"])
                        self.assertEqual(trace["name_evidence"]["source_url"], PUBCHEM_WATER)
            self.assertEqual((len(app.kg_sk.entities), len(app.kg_en.entities)), before)
