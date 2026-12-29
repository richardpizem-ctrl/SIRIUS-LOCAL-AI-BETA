"""A08 retrieval: candidates are not facts, all HTTP mocked."""
from unittest.mock import patch
from unittest import TestCase
from types import SimpleNamespace
import json
from urllib.parse import urlsplit, parse_qs
import test_envoy_sense_gate as fixture
from test_envoy_definitions import page
from runtime5.envoy_meanings import competing_titles, contextual_candidates, material_form_uncertain

class MeaningRetrieval(TestCase):
    setUp=fixture.EnvoySenseGate.setUp
    runtime=fixture.EnvoySenseGate.runtime
    ask=fixture.EnvoySenseGate.ask
    api=fixture.EnvoySenseGate.api
    graph=fixture.EnvoySenseGate.graph
    state=fixture.EnvoySenseGate.state
    persist=fixture.EnvoySenseGate.persist
    q=fixture.EnvoySenseGate.q
    yes=fixture.EnvoySenseGate.yes
    no=fixture.EnvoySenseGate.no
    lookup=fixture.EnvoySenseGate.lookup
    record=fixture.EnvoySenseGate.record
    check_no_write=fixture.EnvoySenseGate.check_no_write

    def _search_rows(self,lang,term,rows):
        underlying=self.api
        def dispatch(url,**kwargs):
            u=urlsplit(url);q=parse_qs(u.query)
            if u.hostname==lang+".wikipedia.org" and q.get("list")==["search"] and q.get("srsearch")==[term]:
                self.calls.append((lang,q))
                data={"query":{"search":rows}}
                return SimpleNamespace(status_code=200,json=lambda: data,text=json.dumps(data),
                    content=json.dumps(data).encode(),headers={})
            return underlying(url,**kwargs)
        self.http.side_effect=dispatch

    def _context_fixture(self,lang,term,title,wrong,body,wrong_body,snippet):
        self.record(lang,term,wrong,wrong_body)
        self.redirects[lang,term]=wrong
        self.record(lang,title,title,body)
        self._search_rows(lang,term,[
            {"title":wrong,"ns":0,"pageid":12,"snippet":"poetry art ordinal"},
            {"title":title,"ns":0,"pageid":13,"snippet":snippet},
            {"title":"Unsafe:outside","ns":4,"pageid":14,"snippet":snippet},
            {"title":"Unrelated","ns":0,"pageid":15,"snippet":"unrelated"}])

    def _choose_and_save(self,lang,term,title):
        before=self.state();result=self.lookup(lang,term)
        self.assertEqual("ENVOY_MEANING_CHOICE",result["inspektor"]["intent"],result)
        self.assertIn(title,result["message"]);self.assertNotIn("Unsafe:",result["message"])
        self.assertNotIn("Unrelated",result["message"]);self.check_no_write(before)
        n=len(self.calls)
        self.assertEqual("ENVOY_MEANING_CHOICE",self.ask(self.yes(lang),lang)["inspektor"]["intent"])
        self.assertEqual(n,len(self.calls));self.check_no_write(before)
        self.assertEqual("ENVOY_MEANING_APPROVAL",self.ask(title,lang)["inspektor"]["intent"])
        self.assertEqual(n,len(self.calls))
        r=self.ask(self.yes(lang),lang)
        self.assertEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"],r)
        self.check_no_write(before)
        self.assertEqual([(lang,[title])],[(l,p.get("titles")) for l,p in self.calls[n:]])
        n=len(self.calls);done=self.ask(self.yes(lang),lang)
        self.assertEqual("audited",done["audit_trace"]["verdict"],done)
        self.assertIn(title.casefold(),self.graph(lang).entities)
        self.assertNotIn(term,self.graph(lang).entities)
        self.assertEqual(n,len(self.calls))
        self.app=self.runtime()
        self.assertIn(title.casefold(),self.graph(lang).entities)
        self.assertNotIn(term,self.graph(lang).entities)
        self.assertEqual("audited",self.ask(self.q(lang,title),lang)["audit_trace"]["verdict"])

    def test_contextual_wrong_redirect_retrieves_exact_selected_title_without_alias(self):
        self.persist()
        cases=[
            ("sk","časomiera na meranie času","Hodiny","Časomerný veršový systém",
             "Hodiny sú prístroj na meranie času.","Časomerný veršový systém je literárny systém.","Hodiny na <span>meranie</span> času."),
            ("en","timer for time measurement","Timekeeping device","Timer (software)",
             "A timekeeping device is an instrument used to measure time.","A timer is a software utility.","Device for time measurement.")]
        for lang,term,title,wrong,body,bad,snippet in cases:
            self._context_fixture(lang,term,title,wrong,body,bad,snippet)
            self._choose_and_save(lang,term,title)

    def test_contextual_missing_article_offers_ranked_candidates(self):
        self.persist();term="zarnox v technike"
        self.record("sk","Zarnox (technika)","Zarnox (technika)","Zarnox je optické zariadenie.")
        self._search_rows("sk",term,[{"title":"Zarnox (hudba)","ns":0,"pageid":3,"snippet":"hudba"},
            {"title":"Zarnox (technika)","ns":0,"pageid":4,"snippet":"v technike"}])
        before=self.state();r=self.lookup("sk",term)
        self.assertEqual("ENVOY_MEANING_CHOICE",r["inspektor"]["intent"],r)
        self.assertLess(r["message"].index("Zarnox (technika)"),r["message"].index("Zarnox (hudba)"))
        self.check_no_write(before)

    def test_compound_and_qualified_titles_are_separate_candidates(self):
        for lang,base,titles in [("SK","konzola",["Herná konzola","Konzola (stavebníctvo)","Konzola (nábytok)"]),
                                  ("EN","console",["Video game console","Console (computing)","Console (furniture)"])]:
            found=competing_titles(base,titles,lang)
            self.assertEqual(set(titles),{r["title"] for r in found})
            self.assertTrue(all(r["candidate_only"] and r["url"].startswith("https://"+lang.lower()+".wikipedia.org/wiki/") for r in found))

    def test_surface_and_singular_titles_are_not_collapsed(self):
        for lang,raw,titles in [("SK","hodiny",["Hodiny","Hodina"]),("EN","glasses",["Glasses","Glass"])]:
            found=competing_titles(raw,titles,lang)
            self.assertEqual(titles,[r["title"] for r in found])
        self.assertEqual(["Console (computing)"],[r["title"] for r in competing_titles("console",["Console (computing)"],"EN")])

    def test_material_plural_exact_surface_search_and_ordinary_definition(self):
        self.persist();before=self.state()
        self.record("en","glasses","Glasses","Glasses are eyewear.")
        self.results["en","glasses"]=["Glasses","Glass"]
        r=self.ask("What are glasses?","en")
        self.assertEqual("ENVOY_PROPOSAL",r["status"],r)
        self.assertIn("glasses",r["message"]);self.check_no_write(before)
        self.assertEqual([],self.calls)
        r=self.ask("YES","en")
        self.assertEqual("ENVOY_MEANING_CHOICE",r["inspektor"]["intent"],r)
        self.assertIn("Glasses",r["message"]);self.assertIn("Glass",r["message"])
        self.assertIn(("en",["glasses"]),[(l,p.get("search")) for l,p in self.calls])
        self.check_no_write(before)
        self.ask("NO","en")
        self.assertEqual("audited",self.ask("What is glass?","en")["audit_trace"]["verdict"])
        self.check_no_write(before)

    def test_generic_material_form_guard_no_entity_specific_rule(self):
        for lang,asked,known,definition in [("EN","zarmexes","zarmex","Zarmex is a synthetic material."),
                                          ("SK","zorlany","zorlan","Zorlan je syntetická látka.")]:
            trace={"verdict":"audited","resolution_type":"normalized","requested_term":asked,"resolved_entity":known,
                "claims":[{"subject":known,"predicate":"definition_brief","value":definition}]}
            self.assertEqual((asked,known),material_form_uncertain({"audit_trace":trace},lang))
            trace["claims"][0]["value"]=known+" is a device." if lang=="EN" else known+" je zariadenie."
            self.assertIsNone(material_form_uncertain({"audit_trace":trace},lang))

    def test_choice_cancel_social_new_topic_session_language_restart(self):
        self.persist()
        for lang,base,titles,thanks,new in [("sk","zavron",["Zavron (umenie)","Zavron (zariadenie)"],"Ďakujem za pomoc","Čo je voda?"),
                                        ("en","velron",["Velron (art)","Velron (device)"],"Thanks","What is water?")]:
            self.results[lang,base]=titles
            for action in ("thanks","new","session","language","restart","invalid"):
                before=self.state();self.lookup(lang,base);n=len(self.calls)
                if action=="thanks":self.ask(thanks,lang)
                elif action=="new":self.ask(new,lang)
                elif action=="session":
                    self.ask("1",lang,"other");self.ask(self.yes(lang),lang,"other")
                    self.ask(self.no(lang),lang)
                elif action=="language":
                    other="en" if lang=="sk" else "sk"
                    self.ask(self.yes(other),other)
                elif action=="restart":self.app=self.runtime()
                else:self.ask("9",lang);self.ask(self.no(lang),lang)
                self.ask(self.yes(lang),lang);self.assertEqual(n,len(self.calls));self.check_no_write(before)

    def test_selected_article_wrong_source_or_unrelated_subject_cannot_answer_or_write(self):
        self.persist()
        for issue in ("url","subject","disambig"):
            lang="en";base="varzex";title="Varzex (device)"
            self.results[lang,base]=[title,"Varzex (art)"]
            self.record(lang,title,title,"Varzex is a device.",ambiguous=issue=="disambig")
            if issue=="url":self.records[lang,title.casefold()]["canonicalurl"]="https://en.wikipedia.org/wiki/Other"
            if issue=="subject":self.records[lang,title.casefold()]["extract"]="Different entity is a device."
            before=self.state();self.lookup(lang,base)
            self.ask(title,lang);r=self.ask("YES",lang)
            self.assertEqual("NOT_FOUND",r["status"],r)
            self.assertNotEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"])
            self.ask("YES",lang);self.check_no_write(before)

    def test_failed_lookup_cache_is_language_and_diacritic_scoped(self):
        e=self.app.envoy_execution_layer
        e.mark_failed("testik","SK")
        self.assertTrue(e.is_failed("testik","SK"))
        self.assertFalse(e.is_failed("testik","EN"))
        self.assertFalse(e.is_failed("testík","SK"))
        with patch("runtime5.envoy_execution_layer_5.monotonic",return_value=10**12):
            self.assertFalse(e.is_failed("testik","SK"))

    def test_broader_unqualified_head_noun_is_not_selectable(self):
        for lang,phrase,head in (("EN","mechanical machine","Machine"),("SK","mechanicky stroj","Stroj")):
            rows=[{"title":head,"ns":0,"pageid":1,"snippet":phrase}]
            self.assertEqual([],contextual_candidates(phrase,rows,lang))
            self.assertEqual([],competing_titles(phrase,[head],lang))

    def test_three_word_modifier_conflicts_and_qualified_domain(self):
        for lang,phrase,wrong,correct in (
            ("EN","red powered machine",["Powered machine","Machine","Blue powered machine"],"Red powered machine"),
            ("SK","cerveny pohyblivy stroj",["Pohyblivy stroj","Stroj","Modry pohyblivy stroj"],"Cerveny pohyblivy stroj")):
            rows=[{"title":name,"ns":0,"pageid":i+1,"snippet":phrase} for i,name in enumerate(wrong+[correct])]
            self.assertEqual([correct],[row["title"] for row in contextual_candidates(phrase,rows,lang)])
            self.assertEqual([],competing_titles(phrase,wrong,lang))
        for lang,phrase,title in (("SK","stavebná konzola","Konzola (stavebníctvo)"),
                                  ("EN","construction console","Console (construction)")):
            self.assertEqual([title],[row["title"] for row in competing_titles(phrase,[title],lang)])
            self.assertEqual([title],[row["title"] for row in contextual_candidates(phrase,[{"title":title,"ns":0,"pageid":1}],lang)])

    def test_broader_redirect_does_not_open_pending_consent(self):
        self.persist()
        for lang,term,title,body in (("SK","mechanicky stroj","Stroj","Stroj je zariadenie."),
                                     ("EN","mechanical machine","Machine","Machine is a device.")):
            lang=lang.lower()
            self.record(lang,term,title,body)
            self.redirects[lang,term]=title
            self.results[lang,term]=[title]
            self._search_rows(lang,term,[{"title":title,"ns":0,"pageid":1,"snippet":term}])
            before=self.state();result=self.lookup(lang,term)
            self.assertIn(result["status"],("NOT_FOUND","NEEDS_CLARIFICATION"),result)
            self.assertNotEqual("ENVOY_MEANING_CHOICE",result["inspektor"]["intent"])
            self.assertNotEqual("ENVOY_WRITE_CONFIRMATION",result["inspektor"]["intent"])
            n=len(self.calls);self.ask(self.yes(lang),lang)
            self.assertEqual(n,len(self.calls));self.check_no_write(before)

    def test_24_synthetic_sense_sets_are_bounded_and_do_not_auto_select(self):
        for lang in ("SK","EN"):
            for i,stem in enumerate(("vexarm","brunex","tilvox","qamber","sanvek","zernox","polvax","klendyr","farnex","merlun","raxen","vordex")):
                options=competing_titles(stem,[stem.title()+" (art)",stem.title()+" (device)",stem.title()+" studio"],lang)
                self.assertEqual(3,len(options));self.assertTrue(all(r["candidate_only"] for r in options))
                rows=[{"title":stem.title()+" (device)","ns":0,"pageid":1,"snippet":"device engineering"},
                      {"title":"Unrelated","ns":0,"pageid":2,"snippet":"irrelevant"},
                      {"title":"Other:bad","ns":4,"pageid":3,"snippet":"device"}]
                context=stem+" in engineering" if lang=="EN" else stem+" v technike"
                self.assertEqual([stem.title()+" (device)"],[r["title"] for r in contextual_candidates(context,rows,lang)])

