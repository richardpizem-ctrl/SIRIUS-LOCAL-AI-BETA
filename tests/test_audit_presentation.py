"""Point 12: typed answer states, response-wide audit IDs, exact metrics and math display."""
import ast
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from inspektor_general.presentation import answer_state,display_math,numbered_parts
from inspektor_general.general import describe_response
from inspektor_general.controller import InspectorGeneral

ROOT=Path(__file__).resolve().parents[1]


def trace(label,origin="Source",url="https://example.test/a",value="Example"):
    return {"verdict":"audited","entity":label,"aspect":["what","definition"],"gaps":[],"retries":0,
            "claims":[{"claim_id":"C1","subject":label,"predicate":"definition","value":value,"rule_id":"stored_attribute","evidence_ids":["E1"]}],
            "evidence":[{"evidence_id":"E1","text":value,"provenance":{"origin":origin,"source_url":url}}]}


class PresentationTests(TestCase):
    def test_delivery_status_is_not_evidence(self):
        supported=trace("topic")
        gap={"verdict":"gap","claims":[],"evidence":[],"gaps":["missing_evidence"]}
        cases=[({"status":"OK"},"informational"),({"status":"OK","audit_trace":supported},"supported"),
               ({"status":"OK","knowledge_gap":True,"audit_trace":gap},"missing"),
               ({"status":"OK","knowledge_gap":True,"comparison_audit":[{"audit_trace":supported},{"audit_trace":gap}]},"partial"),
               ({"status":"OK","claim_verdict":"conflict"},"conflict"),({"status":"OK","claim_verdict":"contradicted","audit_trace":supported},"supported"),
               ({"status":"NEEDS_CLARIFICATION","audit_trace":supported},"clarify"),({"status":"NEEDS_CLARIFICATION","audit_trace":{**gap,"verdict":"rejected","gaps":["contradictory_evidence"]}},"conflict"),
               ({"status":"OK","inspektor":{"intent":"PROVENANCE"},"audit_trace":gap},"source_only"),
               ({"status":"NEEDS_CONFIRMATION","audit_trace":supported},"pending"),({"status":"NOT_FOUND"},"missing"),
               ({"status":"NOT_SUPPORTED"},"unsupported"),({"status":"DENIED"},"error"),({"status":"BLOCKED"},"error"),({"status":"ERROR"},"error"),({"status":"CANCELLED"},"cancelled"),
               ({"status":"OK","private_cookbook":True,"recipe":{"title":"Meal"}},"stored_recipe"),
               ({"status":"OK","response_source":"wikipedia_envoy"},"source_only")]
        for row,expected in cases:
            with self.subTest(expected=expected):self.assertEqual(answer_state(row),expected)

    def test_reader_controls_have_local_non_submit_actions_and_keyboard_scope(self):
        from html.parser import HTMLParser
        class IDs(HTMLParser):
            def __init__(self):super().__init__();self.nodes={}
            def handle_starttag(self,tag,attributes):
                values=dict(attributes)
                if 'id' in values:self.nodes[values['id']]=(tag,values)
        html=(ROOT/'UI_PANEL/ui/index.html').read_text(encoding='utf-8');parser=IDs();parser.feed(html)
        nodes=parser.nodes
        self.assertEqual(nodes['output-window'][1]['tabindex'],'0')
        self.assertEqual(nodes['output-window'][1]['role'],'region')
        self.assertNotIn('reader-controls',nodes)
        self.assertFalse(any(name.startswith('btn-reader-') for name in nodes))
        self.assertNotIn('toggleReaderWrap',html)
        reader=html.split('function scrollReader(action) {',1)[1].split('// Local display setting only:',1)[0]
        for forbidden in ('fetch(', 'sendInput(', 'sendEnvoyChoice(', 'logical_confirmation', 'clipboard'):
            self.assertNotIn(forbidden,reader)
        for key in ('PageUp','PageDown','Home','End','ArrowUp','ArrowDown'):
            self.assertIn(key,reader)
        self.assertIn('e.shiftKey',reader);self.assertIn('e.ctrlKey',reader)
        self.assertIn('["output-window", "output", "answer-source-details"].includes(e.target.id)',reader)
        self.assertIn('captureReaderPosition(reader)',html)
        self.assertIn('restoreReaderPosition(reader, position)',html)
        self.assertNotIn('reader.scrollTop = readingPosition *',html)
        controls=html.split('function updateReaderRegion',1)[1].split('// Local display setting only:',1)[0]
        for forbidden in ('fetch(', 'sendInput(', 'sendEnvoyChoice(', 'logical_confirmation', 'clipboard'):
            self.assertNotIn(forbidden,controls)
        css=(ROOT/'UI_PANEL/ui/style.css').read_text(encoding='utf-8')
        self.assertIn('white-space: pre-wrap; overflow-wrap: anywhere;',css)
        self.assertIn('overflow-x: hidden',css)
        self.assertIn('overflow-y: scroll',css)
        self.assertIn('flex: 1 1 0; min-height: 0',css)
        self.assertNotIn('data-wrap',css)
        self.assertIn('range.setStart(position.node, position.offset)',controls)

    def test_window_workarea_bounds(self):
        from UI_PANEL.window_layout import clamp_bounds
        work=(0,0,1920,1140)
        for before,expected in [((200,269,1580,1062),(200,78,1580,1062)),
                                ((-100,-50,800,600),(0,0,800,600)),
                                ((1770,1040,800,600),(1120,540,800,600)),
                                ((0,0,1942,1222),(0,0,1920,1140)),
                                ((64,64,1312,812),(64,64,1312,812))]:
            with self.subTest(before=before):self.assertEqual(clamp_bounds(before,work),expected)
        self.assertEqual(clamp_bounds((-2000,300,900,900),(-1920,0,1920,1040)),(-1920,140,900,900))
        launcher=(ROOT/'sirius_orchestrator.py').read_text(encoding='utf-8')
        self.assertIn('min_size=(560, 400)',launcher)
        self.assertIn('window.events.shown += lambda: install_workarea_guard(window)',launcher)

    def test_unsupported_is_visible_and_distinct_from_error_in_both_languages(self):
        html=(ROOT/'UI_PANEL/ui/index.html').read_text(encoding='utf-8')
        self.assertIn('unsupported:"Nepodporovaná požiadavka"',html)
        self.assertIn('unsupported:"Unsupported request"',html)
        for status,expected in [('NOT_SUPPORTED','unsupported'),('DENIED','error'),('BLOCKED','error'),('ERROR','error')]:
            self.assertEqual(answer_state({'status':status}),expected)

    def test_composed_trace_ids_unique_without_modifying_source(self):
        parts=[{"label":"a","audit_trace":trace("a",url="https://example.test/a")},
               {"label":"b","audit_trace":trace("b",url="https://example.test/b")},
               {"label":"c","audit_trace":trace("c",url="https://example.test/c")},
               {"label":"gap","audit_trace":None}]
        before=deepcopy(parts)
        renumbered=list(numbered_parts(parts));self.assertEqual(parts,before)
        for i,(_,t) in enumerate(renumbered[:3],1):
            self.assertEqual(t["claims"][0]["claim_id"],f"C{i}")
            self.assertEqual(t["claims"][0]["evidence_ids"],[f"E{i}"])
            self.assertEqual(t["evidence"][0]["evidence_id"],f"E{i}")
        for lang in ("SK","EN"):
            rendered=describe_response({"comparison_audit":parts},lang)
            for i,letter in enumerate("abc",1):
                self.assertEqual(rendered.count(f"C{i}:"),1)
                self.assertEqual(rendered.count(f"E{i}:"),1)
                self.assertIn(f"https://example.test/{letter}",rendered)
            self.assertEqual(parts,before)
            notice="independent verification" if lang=="EN" else "nezávislé overenie"
            self.assertEqual(rendered.count(notice),1)
            self.assertIn(notice,rendered.splitlines()[-1])
            empty=describe_response({"comparison_audit":[{"label":"gap","audit_trace":None}]},lang)
            self.assertNotIn(notice,empty)

    def test_formula_rendering_is_lossless_for_unknown_fragments(self):
        cases=[(r"I = Q t {\displaystyle I={Q \over t}} , kde Q", "I = Q/t, kde Q"),
               (r"{\displaystyle E=mc^{2}}","E = mc²"),(r"{\displaystyle \frac{a+b}{c+d}}","(a+b)/(c+d)"),
               (r"{\displaystyle x_{1}=\alpha}","x₁ = α"), (r"a {\displaystyle a} .","a."),
               (r"{\displaystyle \unknown{x}}",r"{\displaystyle \unknown{x}}"),
               (r"{\displaystyle \frac{x}{y}",r"{\displaystyle \frac{x}{y}"),
               ("CO ≠ Co; H₂O; https://example.test/formula?q=1", "CO ≠ Co; H₂O; https://example.test/formula?q=1")]
        for raw,expected in cases:
            with self.subTest(raw=raw):self.assertEqual(display_math(raw),expected)
        raw=r"I = Q t {\displaystyle I={Q \over t}} , kde Q"
        t=trace("electric current",value=raw);before=deepcopy(t)
        text=describe_response({"audit_trace":t},"EN")
        self.assertIn("I = Q/t",text);self.assertNotIn(r"\displaystyle",text);self.assertEqual(t,before)

    def test_material_comparison_uses_canonical_audit_labels(self):
        # Display names may include an initial uppercase letter while graph keys are lowercase.
        from inspektor_general.comparison_questions import compare
        for lang,a,b in (("SK","železo","oceľ"),("EN","iron","steel")):
            graph=SimpleNamespace(entities={},relations=[])
            result=compare(graph,(a,b),lang)
            self.assertIn(f"{a} =",result["message"])
            self.assertIn(f"{b} =",result["message"])
            self.assertEqual([x["label"] for x in result["comparison_audit"]],[a,b])

    def test_exact_metrics_correct_language_and_zero_no_guess(self):
        tree=ast.parse((ROOT/"sirius_orchestrator.py").read_text(encoding="utf-8"))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="SiriusOrchestrator")
        ns={};methods=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in {"_get_entity_metrics","format_panel_output"}];exec(compile(ast.fix_missing_locations(ast.Module(body=methods,type_ignores=[])),"<panel>","exec"),ns)
        edges=[{"source":"A","relation":"is_a","target":"B"},{"source":"B","relation":"is_a","target":"A"},{"source":"A","relation":"alias","target":"C"},{"source":"A","relation":"is_a","target":"C","status":"quarantined"},{"source":"A","relation":"is_a","target":"A"}]
        obj=SimpleNamespace(runtime=SimpleNamespace(kg_sk=SimpleNamespace(entities={"A":{},"B":{},"C":{},"CO":{},"Co":{}},relations=edges),kg_en=SimpleNamespace(entities={"A":{}},relations=[])))
        obj._get_entity_metrics=lambda e,l="SK":ns["_get_entity_metrics"](obj,e,l)
        self.assertIn("A:1:1",obj._get_entity_metrics("A","SK"))
        self.assertIn("A:0:0",obj._get_entity_metrics("A","EN"));self.assertIn("[METRIC]",obj._get_entity_metrics("A","EN"))
        self.assertIn("CO:0:0",obj._get_entity_metrics("CO","SK"));self.assertEqual(obj._get_entity_metrics("co","SK"),"")
        self.assertEqual(obj._get_entity_metrics("Unknown","SK"),"")
        result={"status":"OK","entity":"A","message":r"I = Q t {\displaystyle I={Q \over t}} , kde Q"}
        self.assertTrue(ns["format_panel_output"](obj,result,language="SK").startswith("I = Q/t, kde Q"))
        self.assertNotIn("[METRIKA]",ns["format_panel_output"](obj,{"status":"OK","message":"hello"},entity_hint="A",language="SK"))
        self.assertIn(r"\displaystyle",result["message"])
        for lang in ("SK","EN"):
            label="[METRIC]" if lang=="EN" else "[METRIKA]"
            for old in ("", "\n[METRIKA] A:9:9", "\n---\n[METRIKA] A:9:9", "\n\n"):
                r={"status":"OK","entity":"A","message":"Answer."+old}
                formatted=ns["format_panel_output"](obj,r,language=lang)
                self.assertEqual(formatted,"Answer.\n---\n"+obj._get_entity_metrics("A",lang))
                self.assertEqual(formatted.count(label),1)
                self.assertEqual(r["message"],"Answer."+old)
        missing=ns["format_panel_output"](obj,{"status":"OK"},entity_hint="A",language="EN")
        self.assertIn("Successful execution is not confirmed",missing)
        self.assertNotIn("integrated",missing)
        self.assertIn("Interakcia bola ukončená",ns["format_panel_output"](obj,{"status":"OK","message":"Interakcia bola ukončená."},language="SK"))

    def test_100_bilingual_actual_inspector_queries_and_source_followups(self):
        nodes={lang:{f"fixture {lang.lower()} {i}":{"definition":f"Definition {i}.","source_url":f"https://example.test/{lang}/{i}"} for i in range(50)} for lang in ("SK","EN")}
        runtime=SimpleNamespace(kg_sk=SimpleNamespace(entities=nodes["SK"],relations=[]),kg_en=SimpleNamespace(entities=nodes["EN"],relations=[]),_process_legacy=lambda x:{"status":"OK","message":"legacy"})
        inspector=InspectorGeneral(runtime);before=deepcopy(nodes)
        with patch("socket.socket.connect",side_effect=AssertionError("offline")):
            for lang in ("SK","EN"):
                for i in range(50):
                    label=f"fixture {lang.lower()} {i}"
                    result=inspector.process({"input":("Čo je " if lang=="SK" else "What is ")+label+"?","language":lang})
                    self.assertEqual(result["answer_state"],"supported",result)
                    self.assertIn(f"https://example.test/{lang}/{i}",result["source_details"])
                    source=inspector.process({"input":"Ukáž zdroj" if lang=="SK" else "Show source","language":lang})
                    self.assertEqual(source["answer_state"],"source_only")
                    self.assertEqual(source["source_details"],result["source_details"])
                    self.assertEqual(source["message"],"SIRIUS: "+source["source_details"])
                    self.assertEqual(source["audit_trace"],result["audit_trace"])

        self.assertEqual(nodes,before)

    def test_candidate_presentation_does_not_mutate_audit(self):
        for lang in ("SK","EN"):
            t=trace("fixture",value="Fixture evidence")
            t["claims"][0]["predicate"]="envoy_aspect_use"
            before=deepcopy(t)
            preview={"status":"pending_confirmation","audit_trace":t,"preview_candidate_predicate":"envoy_aspect_use"}
            candidate=describe_response(preview,lang)
            ordinary=describe_response({"status":"OK","audit_trace":t},lang)
            self.assertIn("candidate evidence" if lang=="EN" else "kandidát na uloženie",candidate)
            self.assertNotIn("(stored attribute)" if lang=="EN" else "(uložený podklad)",candidate)
            self.assertIn("(stored attribute)" if lang=="EN" else "(uložený podklad)",ordinary)
            for value in ("C1:","E1:","Fixture evidence","https://example.test/a"):
                self.assertIn(value,candidate)
                self.assertIn(value,ordinary)
            self.assertEqual(before,t)
            self.assertEqual("pending",answer_state(preview))
            self.assertEqual("cancelled",answer_state({"status":"OK","inspektor":{"intent":"ENVOY_WRITE_CANCELLED"}}))
